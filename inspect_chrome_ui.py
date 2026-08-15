import time
import win32gui
import uiautomation as auto


def main() -> None:
    print("You have 3 seconds to click into the Chrome window you want to inspect...")
    time.sleep(3)

    hwnd = win32gui.GetForegroundWindow()
    window_title = win32gui.GetWindowText(hwnd)

    print(f"Inspecting foreground window: '{window_title}' (hwnd={hwnd})")
    print("=" * 80)

    chrome_window = auto.ControlFromHandle(hwnd)

    if chrome_window is None:
        print("Could not get a UI Automation control from this window handle.")
        return

    print(f"Root control: Name='{chrome_window.Name}', ControlType={chrome_window.ControlTypeName}")
    print("-" * 80)
    print("Walking child controls (this may print a lot)...\n")

    def walk(control, depth=0):
        indent = "  " * depth
        try:
            name = control.Name
            control_type = control.ControlTypeName
            automation_id = control.AutomationId
        except Exception as e:
            print(f"{indent}[Error reading control: {e}]")
            return

        if name:
            print(f"{indent}Name='{name}' | Type={control_type} | AutomationId='{automation_id}'")

        if depth < 6:
            try:
                for child in control.GetChildren():
                    walk(child, depth + 1)
            except Exception:
                pass

    walk(chrome_window)


if __name__ == "__main__":
    main()