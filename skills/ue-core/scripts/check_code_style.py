#!/usr/bin/env python3
"""
Check touched .h/.cpp files against the ue-core coding standard
(see ../SKILL.md and ../references/coding-standard.md).

This is a mechanical, regex-based checker -- it catches the rules that are
cheaply checkable without a real C++ parser, and is deliberately narrow to
avoid false positives eroding trust in the tool. It is not a substitute for
reading the SKILL.md checklist.

Includes a control-flow nesting depth check (FAIL above MAX_NESTING_DEPTH,
see that constant below) that relies on this skill's mandated Allman
brace-on-its-own-line style (plus a K&R same-line fallback) to tell
control-flow blocks (if/else/for/while/do/switch/try/catch) apart from
function/class/struct/namespace scope braces, which don't count toward the
depth. See check_nesting_depth's own docstring for its one deliberate gap.

Also FAILs a ShouldCreateSubsystem override that never calls
Super::ShouldCreateSubsystem, an #include "CQTest.h" outside
its #if <MODULE>_WITH_CQTEST guard (only in modules whose Build.cs defines one), and, on
Perforce, a file whose line endings differ from its depot revision.

Every check below except check_crlf and check_non_ascii_comments operates
on a comment-stripped view of the file (see strip_comments) -- text that
only appears inside a // or /* */ comment (e.g. a doc-comment code example
mentioning UPROPERTY, or nested control flow in a comment block) can't
trigger a false FAIL/WARN.

Usage:
    python check_code_style.py <file> [<file> ...]

Exit code is non-zero if any FAIL-level issue is found in any file.
WARN-level issues are printed but do not affect the exit code -- they are
heuristics that need a human read before acting on them.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

GENERATED_BODY_LEGACY_RE = re.compile(r"GENERATED_(USTRUCT|UCLASS)_BODY\s*\(")
UPROPERTY_RE = re.compile(r"\bUPROPERTY\s*\(")
UFUNCTION_RE = re.compile(r"\bUFUNCTION\s*\(")
ACCESS_SPECIFIER_RE = re.compile(r"^\s*(public|protected|private)\s*:\s*$")
INCLUDE_RE = re.compile(r'^\s*#include\s*[<"]([^">]+)[">]')
BLUEPRINT_READWRITE_RE = re.compile(r"\bBlueprintReadWrite\b")
PADDED_EQUALS_RE = re.compile(r"[^=!<>+\-*/&|^\s]\s{2,}=(?!=)")
CONTROL_FLOW_RE = re.compile(r"^(if|else\s+if|else|for|while|do|switch|try|catch)\b")
# K&R-style same-line opener, e.g. "if (x) {" -- not this skill's mandated
# style, but still recognized so nesting can't hide behind a style deviation.
CONTROL_FLOW_SAMELINE_OPEN_RE = re.compile(r"^(if|else\s+if|else|for|while|do|switch|try|catch)\b.*\{\s*$")

# Max allowed control-flow nesting depth inside a function body (if/else/for/
# while/do/switch/try/catch nested within each other) -- SKILL.md's "reduce
# nesting" guard-clause guidance, made numeric and enforced as FAIL rather
# than left as prose. Depth 7 (a 7th level of nesting) is the first FAIL.
MAX_NESTING_DEPTH = 6


def strip_comments(lines):
    """Return a parallel list of lines with // and /* */ comment text
    blanked out to spaces -- same length and column positions as the
    original, so every other check can regex/index into the result without
    becoming comment-aware itself (fixes UPROPERTY/UFUNCTION/nesting checks
    matching text that only appears in a comment or doc-comment example).

    Tracks "..."/'...' string/char literals just enough to NOT treat a //
    or /* inside one as a real comment start (e.g. TEXT("http://...") or a
    string literal containing a brace) -- but literal *contents* are left
    untouched, not blanked, since check_generated_h_position/
    check_first_include_matches_header need the real text inside an
    #include's quotes.

    `in_block_comment` is the only state carried across lines (a /* */ can
    legitimately span several); string/char literals are assumed to close
    on the line they open, true for ordinary C++ source outside of
    backslash-continued lines (not worth handling for a heuristic checker).
    """
    result = []
    in_block_comment = False
    for line in lines:
        out = list(line)
        in_string = None
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if in_block_comment:
                end = line.find("*/", i)
                stop = n if end == -1 else end + 2
                for k in range(i, stop):
                    out[k] = " "
                if end == -1:
                    i = n
                else:
                    in_block_comment = False
                    i = stop
                continue
            if in_string is not None:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_string:
                    in_string = None
                i += 1
                continue
            if ch == '"' or ch == "'":
                in_string = ch
                i += 1
                continue
            if line[i:i + 2] == "//":
                for k in range(i, n):
                    out[k] = " "
                i = n
                continue
            if line[i:i + 2] == "/*":
                end = line.find("*/", i + 2)
                stop = n if end == -1 else end + 2
                for k in range(i, stop):
                    out[k] = " "
                if end == -1:
                    in_block_comment = True
                    i = n
                else:
                    i = stop
                continue
            i += 1
        result.append("".join(out))
    return result


def line_ending_style(raw_bytes):
    # "CRLF" when every line ends CRLF, "LF" when none does, "mixed" otherwise, None when no lines.
    total = raw_bytes.count(b"\n")
    if total == 0:
        return None
    crlf = raw_bytes.count(b"\r\n")
    if crlf == total:
        return "CRLF"
    return "LF" if crlf == 0 else "mixed"


def depot_line_ending_style(path):
    # Style of the Perforce revision this file was synced from, or None when the file is not in
    # the depot (new file), p4 is unavailable, or the query fails.
    try:
        result = subprocess.run(["p4", "print", "-q", str(path)], capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or not result.stdout:
        return None
    return line_ending_style(result.stdout)


SOURCE_SUFFIXES = (".h", ".cpp")
SUBSYSTEM_SHOULD_CREATE_DEF_RE = re.compile(r"::\s*ShouldCreateSubsystem\s*\(")


def sibling_depot_line_ending_style(path, max_probes=3):
    # For a file with no depot revision: the depot style of its nearest .h/.cpp neighbours (same
    # folder, then the parent folder -- covers the Public/Private split). None when no neighbour
    # has a depot revision. Probes at most max_probes files per folder to keep p4 calls cheap.
    for folder in (path.parent, path.parent.parent):
        if not folder.is_dir():
            continue
        probes = 0
        for candidate in sorted(folder.rglob("*") if folder != path.parent else folder.iterdir()):
            if probes >= max_probes:
                break
            if candidate == path or not candidate.is_file() or candidate.suffix not in SOURCE_SUFFIXES:
                continue
            probes += 1
            style = depot_line_ending_style(candidate)
            if style is not None:
                return style
    return None


def check_crlf(path, raw_bytes, findings):
    # Perforce only: skipped entirely when p4 is not on PATH (git repos).
    if shutil.which("p4") is None:
        return
    # A depot can be mixed: some files stored CRLF, others LF. The edit tool can flatten a
    # CRLF file to LF, making every line show as changed in `p4 diff`. So compare against the
    # depot revision: a mismatch FAILs; a file with no depot revision keeps the old advisory WARN.
    style = line_ending_style(raw_bytes)
    if style is None:
        return
    depot_style = depot_line_ending_style(path)
    if depot_style is not None:
        if style != depot_style:
            findings["FAIL"].append((0, f"line endings are {style} but the depot revision is {depot_style} -- every line will show as changed in p4 diff; resave as {depot_style}"))
        return
    # New file: what it will look like after a teammate syncs is what its neighbours look like
    # now. A new LF file among CRLF neighbours would FAIL the depot comparison on every later edit.
    sibling_style = sibling_depot_line_ending_style(path)
    if sibling_style is not None and style != sibling_style:
        findings["FAIL"].append((0, f"new file is {style} but its neighbours' depot revisions are {sibling_style}; resave as {sibling_style} before adding it"))
        return
    if sibling_style is not None:
        return
    # No depot revision here or nearby (not a Perforce workspace, or a brand-new folder): nothing
    # to compare against, so no finding.


def check_should_create_subsystem_calls_super(lines, findings):
    # UWorldSubsystem::ShouldCreateSubsystem is where DoesSupportWorldType filters by world type.
    # An override that skips Super creates the subsystem in the editor world too (a music
    # subsystem plays in the editor; gameplay state machines run there). Harmless to call for
    # other subsystem bases, so the rule is unconditional.
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        match = SUBSYSTEM_SHOULD_CREATE_DEF_RE.search(line)
        if not match or line.rstrip().endswith(";"):
            i += 1
            continue
        start = i
        depth = 0
        opened = False
        body = []
        while i < n:
            for ch in lines[i]:
                if ch == "{":
                    depth += 1
                    opened = True
                elif ch == "}":
                    depth -= 1
            body.append(lines[i])
            i += 1
            if opened and depth <= 0:
                break
            if not opened and lines[i - 1].rstrip().endswith(";"):
                break
        if opened and "Super::ShouldCreateSubsystem" not in " ".join(body):
            findings["FAIL"].append((start + 1, "ShouldCreateSubsystem override does not call Super::ShouldCreateSubsystem -- UWorldSubsystem's world-type filter (DoesSupportWorldType) lives there; return false early when Super does"))


def check_generated_body(lines, findings):
    for i, line in enumerate(lines, start=1):
        if GENERATED_BODY_LEGACY_RE.search(line):
            findings["FAIL"].append((i, "use GENERATED_BODY() -- not GENERATED_USTRUCT_BODY()/GENERATED_UCLASS_BODY()"))


def _find_matching_paren(text, open_idx):
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def _macro_close(lines, start_idx, open_idx):
    """Return (line_idx, col_idx) of the closing paren for a macro call that
    starts at lines[start_idx][open_idx] == '(', scanning forward across
    lines if the argument list is multi-line."""
    depth = 0
    for j in range(start_idx, len(lines)):
        text = lines[j]
        col_start = open_idx if j == start_idx else 0
        for i in range(col_start, len(text)):
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
                if depth == 0:
                    return j, i
    return None, None


def check_macro_own_line(lines, findings):
    # UPROPERTY/UFUNCTION must be on their own line; declaration follows on
    # the next line.
    for i, line in enumerate(lines):
        for macro_re, name in ((UPROPERTY_RE, "UPROPERTY"), (UFUNCTION_RE, "UFUNCTION")):
            m = macro_re.search(line)
            if not m:
                continue
            close_line, close_col = _macro_close(lines, i, m.end() - 1)
            if close_line != i or close_col is None:
                continue  # multi-line macro args -- nothing to flag here
            after = line[close_col + 1:].strip()
            if after:
                findings["FAIL"].append((i + 1, f"{name}(...) must be alone on its line -- found trailing code: {after!r}"))


def check_blank_line_between_declarations(lines, findings):
    # A UPROPERTY/UFUNCTION + its declaration line form a pair; consecutive
    # pairs need a blank line between them.
    last_decl_end = None
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        m = UPROPERTY_RE.search(line) or UFUNCTION_RE.search(line)
        if m:
            if last_decl_end is not None and i - last_decl_end == 1:
                findings["FAIL"].append((i + 1, "missing blank line before this UPROPERTY/UFUNCTION"))
            close_line, close_col = _macro_close(lines, i, m.end() - 1)
            if close_line is None:
                last_decl_end = i
                i += 1
                continue
            has_trailing_on_close_line = bool(lines[close_line][close_col + 1:].strip())
            # Declaration sits on the macro's closing line if there's code
            # after the paren there; otherwise it's the following line.
            decl_end = close_line if has_trailing_on_close_line else min(close_line + 1, n - 1)
            last_decl_end = decl_end
            i = decl_end + 1
            continue
        if line.strip() != "":
            last_decl_end = None
        i += 1


def check_generated_h_position(lines, findings):
    generated_h_line = None
    for i, line in enumerate(lines, start=1):
        m = INCLUDE_RE.match(line)
        if not m:
            continue
        if m.group(1).endswith(".generated.h"):
            generated_h_line = i
            continue
        if generated_h_line is not None:
            findings["FAIL"].append((i, "#include after .generated.h -- .generated.h must be the last include"))


def check_first_include_matches_header(path, lines, findings):
    if path.suffix.lower() != ".cpp":
        return
    expected = path.stem + ".h"
    for line in lines:
        m = INCLUDE_RE.match(line)
        if not m:
            continue
        actual = Path(m.group(1)).name
        if actual != expected:
            findings["WARN"].append((0, f"first #include is {actual!r}, expected own header {expected!r} first"))
        return


def check_blueprint_readwrite_on_private(lines, findings):
    # A stack of "access level in effect at this brace depth", one entry
    # per open brace (file scope is the always-present bottom entry). Every
    # "{" pushes a fresh None ("unknown access, don't flag") rather than
    # inheriting the enclosing scope's label -- a nested class/struct's own
    # public:/private: labels are independent of the outer class's, and a
    # function body reusing BlueprintReadWrite in a string/comment (already
    # excluded upstream by comment-stripping) shouldn't inherit either. On
    # "}", pop back to the enclosing scope's own access level, so it's
    # correctly restored once a nested type's body closes -- previously a
    # flat depth counter reset access to None only at depth <= 0 (the
    # outermost class), so a member declared after a nested private
    # struct/class closed was wrongly still treated as private.
    access_stack = [None]
    for i, line in enumerate(lines, start=1):
        m = ACCESS_SPECIFIER_RE.match(line)
        if m:
            access_stack[-1] = m.group(1)
            continue
        if access_stack[-1] == "private" and BLUEPRINT_READWRITE_RE.search(line):
            findings["FAIL"].append((i, "BlueprintReadWrite not allowed on a private member -- use BlueprintReadOnly + AllowPrivateAccess, or a public getter"))
        for ch in line:
            if ch == "{":
                access_stack.append(None)
            elif ch == "}" and len(access_stack) > 1:
                access_stack.pop()


def check_nesting_depth(code_lines, findings):
    # code_lines is already comment-stripped (see strip_comments) -- a
    # brace or keyword that only appears inside a comment (e.g. a doc-
    # comment code example) can't be miscounted.
    #
    # Relies on the Allman brace-on-its-own-line rule this skill already
    # mandates: a control-flow block's opening brace is a line by itself,
    # preceded by a line starting with if/else/else if/for/while/do/switch/
    # try/catch. Also recognizes the K&R same-line form ("if (x) {") so a
    # style deviation can't hide nesting from this check even though
    # nothing else here enforces Allman independently. Only those braces
    # count toward nesting depth -- braces opening a function/class/struct/
    # namespace/plain scope body do not, since the guard-clause guidance
    # this enforces is about control-flow nesting, not scope nesting.
    #
    # Known gap, deliberately not chased: a fully single-line-packed block
    # (e.g. a compact lambda body "[]() { if (a) { if (b) { ... } } }" all
    # on one line) is invisible to this line-oriented check -- closing it
    # needs a real per-character brace tokenizer, which is a heavier
    # instrument than this "deliberately narrow" checker (see module
    # docstring) is designed to be, and this codebase's code (unlike this
    # gap's own adversarial test case) doesn't write control flow that way.
    #
    # Preprocessor directive lines (#if/#else/#endif/etc.) are transparent:
    # neither counted as a brace-relevant line nor allowed to become
    # prev_meaningful, so a shared Allman body straddling #if/#else
    # branches still gets attributed to whichever branch's real
    # control-flow line precedes it instead of to the #endif.
    is_control_stack = []
    depth = 0
    prev_meaningful = ""
    for i, line in enumerate(code_lines, start=1):
        stripped = line.strip()
        if stripped == "" or stripped.startswith("#"):
            continue

        same_line_open = CONTROL_FLOW_SAMELINE_OPEN_RE.match(stripped)
        if stripped == "{" or same_line_open:
            is_control = bool(same_line_open) or bool(CONTROL_FLOW_RE.match(prev_meaningful))
            is_control_stack.append(is_control)
            if is_control:
                depth += 1
                if depth > MAX_NESTING_DEPTH:
                    findings["FAIL"].append((i, f"control-flow nesting depth {depth} exceeds the limit of {MAX_NESTING_DEPTH} -- extract a helper method, add a guard clause/early return, or flatten with a loop instead of nesting further"))
        elif stripped.startswith("}"):
            if is_control_stack and is_control_stack.pop():
                depth -= 1

        prev_meaningful = stripped


def check_non_ascii_comments(lines, findings):
    in_block_comment = False
    for i, line in enumerate(lines, start=1):
        text = line
        if in_block_comment:
            end = text.find("*/")
            if end == -1:
                comment_text = text
            else:
                comment_text = text[:end]
                in_block_comment = False
        else:
            line_comment = text.find("//")
            block_start = text.find("/*")
            if block_start != -1 and (line_comment == -1 or block_start < line_comment):
                end = text.find("*/", block_start + 2)
                if end == -1:
                    comment_text = text[block_start:]
                    in_block_comment = True
                else:
                    comment_text = text[block_start:end]
            elif line_comment != -1:
                comment_text = text[line_comment:]
            else:
                continue
        if any(ord(ch) > 127 for ch in comment_text):
            findings["WARN"].append((i, "non-ASCII character in comment -- use plain ASCII (--, //, no em dashes/curly quotes)"))


def check_alignment_padding(lines, findings):
    # lines is comment-stripped, so a comment-only line is now blank (won't
    # match) and a trailing inline comment after real code no longer risks
    # a false match inside the comment text -- no separate comment guard
    # needed here anymore.
    for i, line in enumerate(lines, start=1):
        if PADDED_EQUALS_RE.search(line):
            findings["WARN"].append((i, "possible alignment padding before '=' -- use a single space"))


CQTEST_MACRO_RE = re.compile(r"\b(\w+_WITH_CQTEST)\b")


def module_cqtest_macro(path):
    # The guard macro the owning module's Build.cs defines (e.g. MYGAME_WITH_CQTEST), or None when
    # the module defines none -- then the include is not checked (plugins often link CQTest
    # unconditionally). Walks up from the file to the nearest folder holding a *.Build.cs.
    for folder in Path(path).resolve().parents:
        build_files = list(folder.glob("*.Build.cs"))
        if build_files:
            match = CQTEST_MACRO_RE.search(build_files[0].read_text(encoding="utf-8", errors="replace"))
            return match.group(1) if match else None
    return None


def check_cqtest_include_guard(path, lines, findings):
    macro = module_cqtest_macro(path)
    if macro is None:
        return
    # The module links CQTest only outside Shipping/Test and defines <MODULE>_WITH_CQTEST=1/0
    # (the installed engine has no Shipping CQTest binaries). WITH_AUTOMATION_TESTS can't guard the
    # include: it is defined inside Misc/AutomationTest.h.
    for i, line in enumerate(lines):
        if not re.match(r'\s*#\s*include\s*[<"]CQTest\.h[>"]', line):
            continue
        prev = next((lines[j].strip().lstrip("\ufeff") for j in range(i - 1, -1, -1) if lines[j].strip()), "")  # first line may carry a UTF-8 BOM
        if not re.match(r"#\s*if\b.*\b" + re.escape(macro) + r"\b", prev):
            findings["FAIL"].append((i + 1, f'#include "CQTest.h" must sit directly inside #if {macro} ... #endif -- Shipping builds have no CQTest module'))


# --- Lint checks for rules that used to live only in SKILL.md prose ---
# Each message names the rule and the reason, so the agent fixes the cause instead of guessing.

CHECK_MACRO_RE = re.compile(r"(?<![\w.>:])(check|checkf)\s*\(")
SHARED_PTR_ON_UOBJECT_RE = re.compile(r"\bT(SharedPtr|SharedRef|UniquePtr|WeakPtr)\s*<\s*(const\s+)?([UA][A-Z]\w*)\s*>")
CONTROL_HEAD_RE = re.compile(r"^\s*(?:\}\s*)?(if|else\s+if|for|while)\s*(constexpr\s*)?\(")
RAW_UOBJECT_MEMBER_RE = re.compile(r"^\s*(?:class\s+)?([UA][A-Z]\w*)\s*\*\s*(\w+)\s*(?:=\s*(?:nullptr|NULL)\s*)?;\s*$")
SOFT_PTR_MEMBER_RE = re.compile(r"\bTSoft(?:Object|Class)Ptr\s*<[^;>]*>\s+(\w+)\s*(?:=[^;]*)?;")
LOAD_CALL_RE = re.compile(r"LoadSynchronous|RequestAsyncLoad|LoadAsync|AsyncLoad|ToSoftObjectPath|LoadPackage")


def check_check_macro(lines, findings):
    for i, line in enumerate(lines, start=1):
        if CHECK_MACRO_RE.search(line):
            findings["WARN"].append((i, "check()/checkf() compiles out of Shipping, so the validation silently vanishes in the build where failures are hardest to debug -- use ensureAlwaysMsgf (or a logged if/return for bad input)"))


def check_shared_ptr_on_uobject(lines, findings):
    for i, line in enumerate(lines, start=1):
        m = SHARED_PTR_ON_UOBJECT_RE.search(line)
        if m:
            findings["FAIL"].append((i, f"T{m.group(1)}<{m.group(3)}>: a UObject is owned by the garbage collector, and a refcount on top of it leaks or double-frees -- use UPROPERTY() TObjectPtr<> to own it, TWeakObjectPtr<> to observe it"))


def check_braceless_control_flow(lines, findings):
    n = len(lines)
    for i, line in enumerate(lines):
        stripped = line.strip()
        body = None
        m = CONTROL_HEAD_RE.match(line)
        if m:
            close = _find_matching_paren(line, line.index("(", m.start(1)))
            if close is None:
                continue  # condition spans lines: not checked
            body = line[close + 1:].strip()
            if body == ";":
                continue  # do { } while (x); or an intentional empty loop
        elif re.match(r"^(\}\s*)?else\s*$", stripped):
            body = ""
        elif re.match(r"^(\}\s*)?else\s+(?!if\b)\S", stripped):
            body = stripped.split("else", 1)[1].strip()
        else:
            continue
        if body == "":
            nxt = next((lines[j].strip() for j in range(i + 1, n) if lines[j].strip()), "")
            if nxt.startswith("{") or nxt.startswith("#"):
                continue
        elif body.startswith("{"):
            continue
        findings["FAIL"].append((i + 1, "control-flow body without braces -- always use Allman braces, even for one statement: a line added later under a braceless if silently runs unconditionally"))


def check_raw_uobject_member(lines, findings):
    depth = 0
    for i, line in enumerate(lines):
        m = RAW_UOBJECT_MEMBER_RE.match(line) if depth >= 1 else None
        if m:
            prev = [lines[j] for j in range(max(0, i - 4), i) if lines[j].strip()]
            if not any(UPROPERTY_RE.search(p) for p in prev[-2:]):
                findings["FAIL"].append((i + 1, f"raw {m.group(1)}* member '{m.group(2)}' without UPROPERTY -- invisible to the garbage collector, so it dangles once the object is collected; use UPROPERTY() TObjectPtr<{m.group(1)}> (owning) or TWeakObjectPtr<{m.group(1)}> (non-owning)"))
        depth += line.count("{") - line.count("}")


def _matching_cpp(header):
    stem = header.stem
    for folder in (header.parent, header.parent.parent):
        for candidate in folder.rglob(stem + ".cpp"):
            return candidate
    return None


def check_soft_pointer_load_site(path, lines, findings):
    members = [(i, m.group(1)) for i, line in enumerate(lines, start=1) for m in SOFT_PTR_MEMBER_RE.finditer(line)]
    if not members:
        return
    cpp = _matching_cpp(Path(path).resolve())
    if cpp is None:
        return
    cpp_lines = strip_comments(cpp.read_text(encoding="utf-8", errors="replace").split("\n"))
    for i, name in members:
        if not any(re.search(r"\b" + re.escape(name) + r"\b", l) and LOAD_CALL_RE.search(l) for l in cpp_lines):
            findings["WARN"].append((i, f"soft pointer '{name}' has no load site in {cpp.name} -- Get() never loads, so it stays null at runtime; add RequestAsyncLoad (or LoadSynchronous with a comment saying why a hitch is fine), unless another class loads it"))


def check_file(path):
    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = text.split("\n")
    # Drop the CRLF check's trailing artifact from splitlines-on-\n.
    findings = {"FAIL": [], "WARN": []}

    # Comment-stripped view, shared by every check below except check_crlf
    # (needs raw bytes) and check_non_ascii_comments (needs the opposite --
    # the actual comment text, to inspect it for non-ASCII characters).
    code_lines = strip_comments(lines)

    check_crlf(path, raw_bytes, findings)
    check_generated_body(code_lines, findings)
    check_should_create_subsystem_calls_super(code_lines, findings)
    check_macro_own_line(code_lines, findings)
    check_blank_line_between_declarations(code_lines, findings)
    check_generated_h_position(code_lines, findings)
    check_first_include_matches_header(path, code_lines, findings)
    check_blueprint_readwrite_on_private(code_lines, findings)
    check_cqtest_include_guard(path, code_lines, findings)
    check_nesting_depth(code_lines, findings)
    check_non_ascii_comments(lines, findings)
    check_alignment_padding(code_lines, findings)
    check_check_macro(code_lines, findings)
    check_shared_ptr_on_uobject(code_lines, findings)
    check_braceless_control_flow(code_lines, findings)
    if path.suffix.lower() in (".h", ".hpp"):
        check_raw_uobject_member(code_lines, findings)
        check_soft_pointer_load_site(path, code_lines, findings)

    return findings


def main(argv):
    if not argv:
        print(__doc__)
        return 2

    had_fail = False
    for arg in argv:
        path = Path(arg)
        if not path.is_file():
            print(f"{arg}: not a file, skipping")
            continue
        if path.suffix.lower() not in (".h", ".hpp", ".cpp"):
            print(f"{arg}: not a .h/.cpp file, skipping")
            continue

        findings = check_file(path)
        if not findings["FAIL"] and not findings["WARN"]:
            print(f"{path}: OK")
            continue

        for line_no, msg in sorted(findings["FAIL"]):
            loc = f"{path}:{line_no}" if line_no else str(path)
            print(f"{loc}: FAIL: {msg}")
        for line_no, msg in sorted(findings["WARN"]):
            loc = f"{path}:{line_no}" if line_no else str(path)
            print(f"{loc}: WARN: {msg}")

        if findings["FAIL"]:
            had_fail = True

    return 1 if had_fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
