import subprocess
import json
import re
import sys
import os

def has_test_files(project_dir):
    """Return True if any .cpp file under project_dir contains CQTest macros."""
    source_dir = os.path.join(project_dir, "Source")
    if not os.path.isdir(source_dir):
        return False
    for root, _, files in os.walk(source_dir):
        for fname in files:
            if not fname.endswith(".cpp"):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                if "TEST(" in content or "TEST_CLASS(" in content:
                    return True
            except OSError:
                pass
    return False


def run():
    # 1. Handle arguments: first arg is the project directory
    if len(sys.argv) < 2:
        print("Usage: python run_ue_tests.py <ProjectDirectory> [TestFilter]")
        sys.exit(1)

    project_dir = sys.argv[1]
    test_filter_arg = sys.argv[2] if len(sys.argv) > 2 else None

    # Early exit: skip the editor launch entirely if no test files exist
    if not has_test_files(project_dir):
        print("--- UE Automation Test Runner ---")
        print("No test files found (no TEST() / TEST_CLASS() macros in Source/).")
        print("Skipping test run.")
        print("---------------------------------")
        print("\nOVERALL STATUS: SKIPPED (no tests)")
        sys.exit(0)

    # Automatically resolve the path to detect_ue.py in the sibling ue-ci skill
    # Expected: .../skills/ue-test/scripts/run_ue_tests.py
    # Target:   .../skills/ue-ci/scripts/detect_ue.py
    script_dir = os.path.dirname(os.path.abspath(__file__))
    detect_script = os.path.abspath(os.path.join(script_dir, "..", "..", "ue-ci", "scripts", "detect_ue.py"))
    
    if not os.path.exists(detect_script):
        # Fallback for alternative installations
        print(f"Error: Could not find detect_ue.py at {detect_script}")
        sys.exit(1)

    try:
        # Run detection on provided project directory
        result = subprocess.check_output([sys.executable, detect_script, project_dir], stderr=subprocess.STDOUT)
        config = json.loads(result)
    except subprocess.CalledProcessError as e:
        print(f"Error executing detection script: {e.output.decode()}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error during detection: {e}")
        sys.exit(1)

    if "error" in config:
        print(f"Detection error: {config['error']}")
        sys.exit(1)

    editor_cmd = config.get('engine', {}).get('editor_cmd')
    uproject_path = config.get('uproject', {}).get('path')

    if not editor_cmd or not uproject_path:
        print("Error: Could not determine UnrealEditor-Cmd path or .uproject path.")
        sys.exit(1)

    # detect_ue.py's editor_cmd always points at the plain (Development-config) Cmd exe.
    # If the project's game modules were last built in a non-Development configuration
    # (e.g. DebugGame), that plain exe loads a DIFFERENT, stale module DLL that never sees
    # this session's changes -- tests silently fail to register (compile clean, "0 found")
    # with no error, because CQTest's own registration code just never runs against the
    # code actually being tested. Swap to the matching "-Win64-<Config>-Cmd.exe" variant
    # when one exists on disk.
    detected_config = (config.get('last_build_configuration') or {}).get('configuration')
    if detected_config and detected_config != "Development":
        base_dir = os.path.dirname(editor_cmd)
        base_name = os.path.basename(editor_cmd)
        config_variant = os.path.join(base_dir, base_name.replace("UnrealEditor-Cmd.exe", f"UnrealEditor-Win64-{detected_config}-Cmd.exe"))
        # Shipping/Test have no editor Cmd exe: a Shipping compile check after the DebugGame build
        # would otherwise drop the run to the stale Development DLL. Fall back to DebugGame first.
        debuggame_variant = os.path.join(base_dir, base_name.replace("UnrealEditor-Cmd.exe", "UnrealEditor-Win64-DebugGame-Cmd.exe"))
        if os.path.exists(config_variant):
            print(f"Note: last build configuration detected as '{detected_config}' -- using {os.path.basename(config_variant)} instead of the Development-config Cmd exe.")
            editor_cmd = config_variant
        elif detected_config in ("Shipping", "Test") and os.path.exists(debuggame_variant):
            print(f"Note: last build configuration detected as '{detected_config}' (no editor exe) -- using {os.path.basename(debuggame_variant)}, the editor config this project builds (see the UE Build Cache).")
            editor_cmd = debuggame_variant
        else:
            print(f"Warning: last build configuration detected as '{detected_config}', but {config_variant} does not exist -- falling back to the Development-config Cmd exe. Tests may not reflect this session's changes if the project's game modules aren't actually built in Development config.")

    # 2. Set filter
    # Default: every project test. Project tests are named "Game.*"; keep the dot -- a bare
    # "Game" also matches engine tests and the run exits 255.
    test_filter = test_filter_arg if test_filter_arg else "Game."
    
    print(f"--- UE Automation Test Runner ---")
    print(f"Project: {os.path.basename(uproject_path)}")
    print(f"Filter:  {test_filter if test_filter else 'All Project Tests'}")
    print(f"Engine:  {config.get('engine', {}).get('version', 'Unknown')}")
    print(f"---------------------------------")

    try:
        outcome = run_tests(editor_cmd, uproject_path, test_filter)
    except Exception as e:
        print(f"Failed to execute test command: {e}")
        sys.exit(1)

    if not outcome["tests_found"] and outcome["returncode"] != 0:
        sys.exit(1)

    failed = sorted(name for name, result in outcome["completed"].items() if result != "Success")
    unfinished = sorted(name for name in outcome["started"] if name not in outcome["completed"])
    returncode = outcome["returncode"]

    # Flake guard: the runner sometimes exits non-zero (255) with every
    # completed test passing, because one test started but never logged its completion line.
    # Name those tests and rerun them once -- or the whole filter once when none can be named.
    if returncode != 0 and outcome["tests_found"] and not failed:
        if unfinished:
            print(f"\nExit code {returncode} with no failed test; {len(unfinished)} test(s) started but never completed:")
            for name in unfinished:
                print(f"  - {name}")
            rerun_filter = "+".join(unfinished)
        else:
            print(f"\nExit code {returncode} with every test passing and none unfinished; rerunning the filter once.")
            rerun_filter = test_filter
        print(f"--- Rerun: {rerun_filter} ---")
        rerun = run_tests(editor_cmd, uproject_path, rerun_filter)
        rerun_failed = sorted(name for name, result in rerun["completed"].items() if result != "Success")
        rerun_unfinished = sorted(name for name in rerun["started"] if name not in rerun["completed"])
        if rerun["returncode"] == 0 and not rerun_failed and not rerun_unfinished:
            print(f"\nOVERALL STATUS: SUCCESS (first run exit {returncode} was a flake; rerun of {len(unfinished) or 'all'} clean)")
            sys.exit(0)
        failed, unfinished, returncode = rerun_failed, rerun_unfinished, rerun["returncode"] or 1

    if returncode == 0:
        print(f"\nOVERALL STATUS: SUCCESS")
    else:
        if failed:
            print("\nFailed tests:\n" + "\n".join(f"  - {name}" for name in failed))
        if unfinished:
            print("\nStarted but never completed:\n" + "\n".join(f"  - {name}" for name in unfinished))
        print(f"\nOVERALL STATUS: FAILED (Exit Code: {returncode})")
    sys.exit(returncode)


NAME_PATTERN = re.compile(r"Path=\{([^}]*)\}")  # full test path, usable as a rerun filter
RESULT_PATTERN = re.compile(r"Result=\{([^}]*)\}")


def parse_test_line(line, started, completed):
    """Records 'Test Started. Name={n} Path={X}' / 'Test Completed. Result={R} Name={n} Path={X}' lines by Path."""
    name = NAME_PATTERN.search(line)
    if not name:
        return
    if "Test Started." in line:
        started.add(name.group(1))
    elif "Test Completed." in line:
        result = RESULT_PATTERN.search(line)
        completed[name.group(1)] = result.group(1) if result else "Unknown"


def run_tests(editor_cmd, uproject_path, test_filter):
    """Runs one headless automation pass; returns returncode, tests_found, started, completed."""
    # -ExecCmds="Automation RunTests <filter>; Quit"
    # -stdout -FullStdOutLogOutput: Mandatory for terminal visibility
    # -unattended -nullrhi -nosplash -nopause: For Headless execution
    cmd = [
        editor_cmd,
        uproject_path,
        f"-ExecCmds=Automation RunTests {test_filter}; Quit",
        "-stdout",
        "-FullStdOutLogOutput",
        "-unattended",
        "-nullrhi",
        "-nosplash",
        "-nopause"
    ]
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env, encoding='utf-8', errors='replace')

    tests_found = False
    started = set()
    completed = {}
    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break
        if not line:
            continue
        if "No automation tests matched" in line:
            print(f"ERROR: No tests matched filter '{test_filter}'")
            tests_found = False
        if "Found" in line and "automation tests based on" in line:
            print(line.strip())
            tests_found = True
        if "Test Started." in line or "Test Completed." in line:
            # Format: LogAutomationController: Display: Test Completed. Result={Success} Name={...}
            parse_test_line(line, started, completed)
            parts = line.split("Display: ")
            if len(parts) > 1:
                print(parts[1].strip())
        if "LogAutomation: Error:" in line or "LogAutomation: Warning:" in line:
            print(line.strip())
    process.wait()
    return {"returncode": process.returncode, "tests_found": tests_found, "started": started, "completed": completed}

if __name__ == "__main__":
    run()
