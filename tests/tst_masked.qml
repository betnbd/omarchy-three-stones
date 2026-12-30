import QtQuick
import QtTest

// Two displays sharing a disposable model. No compositor or authentication service.
Item {
  width: 1024
  height: 640

  component DummyShell: QtObject {
    id: host
    readonly property var colors: ({background: "#121212", foreground: "#eeeeee", accent: "#ccaaff", error: "#ff0000"})
    property string phase: "password"
    property real progress: 0.4
    property string message: ""
    readonly property Password password: Password { editable: host.phase === "password" }
    readonly property Layouts layouts: Layouts { layout: "us,de" }
    property string submission: ""
    property bool dismissed: false
    function submit() { submission = password.take(); phase = "progress" }
    function dismiss() { dismissed = true; password.clear() }
    function showPointer() {}
  }

  DummyShell { id: disk }
  DummyShell { id: login; readonly property string user: "dummy" }
  property var active: disk
  TestSplash { id: first; shell: active }
  TestSplash { id: second; shell: active }

  TestCase {
    name: "MaskedPrompts"
    when: windowShown

    function init_data() {
      return [{tag: "disk", shell: disk}, {tag: "login", shell: login}]
    }

    function setup(data) {
      active = data.shell
      active.phase = "password"
      active.password.take()
      active.dismissed = false
      active.submission = ""
      active.layouts.index = 0
      second.inputItem.forceActiveFocus()
      verify(second.inputItem.activeFocus)
      compare(second.inputItem.echoMode, TextInput.Password)
      compare(second.inputItem.opacity, 0)
    }

    // Inspect every label, including invisible ones.
    function checkLabels(item, canary) {
      if (typeof item.text === "string") verify(!item.text.includes(canary))
      for (const child of item.children) checkLabels(child, canary)
    }

    function checkMask(count, canary) {
      for (const screen of [first, second]) {
        compare(screen.dotCount, count)
        compare(screen.inputItem.text, "")
        checkLabels(screen, canary)
      }
    }

    function test_noReveal(data) {
      setup(data)
      const canary = "dummy-only"
      active.password.append(canary)
      keyClick(Qt.Key_Tab)
      checkMask(canary.length, canary)
      verify(!active.password.revealed)
      verify(second.inputItem.activeFocus)
      keyPress(Qt.Key_F8, Qt.AltModifier)
      checkMask(canary.length, canary)
      verify(!active.password.revealed && !active.password.revealHeld)
      keyRelease(Qt.Key_F8, Qt.AltModifier)
      mouseClick(second.fieldItem, second.fieldItem.width - 21, second.fieldItem.height / 2)
      verify(!active.password.revealed && !active.password.revealHeld)
      compare(active.password.text, canary)
      // The stock model still supports reveal. The view must ignore it.
      active.password.revealed = true
      active.password.revealHeld = true
      checkMask(canary.length, canary)
      active.password.take()
    }

    function test_editAndDismiss(data) {
      setup(data)
      active.password.failed = true
      keyClick(Qt.Key_A)
      keyClick(Qt.Key_B)
      verify(!active.password.failed)
      compare(active.password.text.toLowerCase(), "ab")
      keyClick(Qt.Key_Backspace)
      compare(first.dotCount, 1)
      keyClick(Qt.Key_Tab, Qt.ShiftModifier)
      compare(active.layouts.index, 1)
      mouseClick(second.layoutButton)
      compare(active.layouts.index, 0)
      compare(active.password.text.toLowerCase(), "a")
      keyClick(Qt.Key_Escape)
      verify(active.dismissed)
      compare(first.dotCount, 0)
      compare(second.dotCount, 0)
    }

    function test_submit(data) {
      setup(data)
      second.inputItem.text = "ê\uD83D\uDE00"
      checkMask(2, "ê")
      keyClick(Qt.Key_Delete)
      checkMask(1, "ê")
      const suffix = "canary-".repeat(200)
      active.password.append(suffix)
      const limit = Math.floor((second.fieldItem.width - 47) / 12) + 1
      checkMask(limit, "canary-")
      keyClick(Qt.Key_Return)
      compare(active.submission, "ê" + suffix)
      compare(active.password.text, "")
      verify(!first.fieldItem.visible && !second.fieldItem.visible)
      verify(!first.layoutButton.visible && !second.layoutButton.visible)
      keyClick(Qt.Key_B)
      compare(active.password.text, "")
    }
  }
}
