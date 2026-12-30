import QtQuick
import qs.Commons
import qs.Commons as Commons

Item {
  id: root

  property bool fingerprintConfigured: false
  property bool fingerprintUnavailable: false
  property bool authenticatingPassword: false
  property string failureMessage: ""
  property int failedAttempts: 0
  property bool inputEnabled: true
  property bool loadBackground: true
  property string passwordText: ""
  property bool syncingPasswordText: false
  property bool viewReady: false
  property bool preview: false

  readonly property string placeholderText: Commons.I18n.t("lock.enterPassword")
  readonly property int fieldWidth: Math.floor(Math.min(gate.gap * 0.84, 304 * gate.unit))
  readonly property int fieldHeight: Math.round(Math.max(36, 46 * gate.unit))
  readonly property int fieldFontSize: Math.round(Math.max(13, 16 * gate.unit))
  readonly property int passwordDotFontSize: Math.round(fieldFontSize * 1.15)
  readonly property int passwordDotLetterSpacing: Math.round(fieldFontSize * 0.22)
  readonly property string typeface: "JetBrainsMono Nerd Font"
  // Space to keep clear on each side of the field for the fingerprint icon
  // (icon width plus a gap) so the centered dots never run under it.
  readonly property real fingerprintReserve: fingerprintConfigured ? Math.round(fingerprintIcon.implicitWidth + 12) : 0
  // Shrink the dots to fit once the password outgrows the field, so every
  // keystroke stays visible — otherwise long passwords clip with no feedback.
  readonly property real passwordDotScale: dotMetrics.advanceWidth > 0
    ? Math.min(1, (passwordInput.width - 4) / dotMetrics.advanceWidth)
    : 1
  readonly property bool showPasswordCursor: inputEnabled && !authenticatingPassword && failureMessage.length === 0
  readonly property bool errorState: failureMessage.length > 0

  signal submitPassword(string password)
  signal passwordTextEdited(string password)
  signal clearFailureRequested()
  signal wakeRequested()

  function forcePasswordFocus() {
    passwordInput.forceActiveFocus()
  }

  function clearPassword() {
    passwordTextEdited("")
  }

  // Waking a DPMS-blanked display can stall the compositor for seconds while
  // the monitor modesets, so the wake key's release arrives late and client-side
  // key repeat floods the field with that character. A held key has no business
  // typing a password; only holding Backspace/Delete to clear stays useful.
  function dropsAutoRepeat(key) {
    return key !== Qt.Key_Backspace && key !== Qt.Key_Delete
  }

  function syncPasswordText() {
    if (passwordInput.text === passwordText) return
    syncingPasswordText = true
    passwordInput.text = passwordText
    syncingPasswordText = false
  }

  // The field loses focus while a password is checked (it is disabled then),
  // and forcing focus onto it would not stick until the check ends.
  function restorePasswordFocus() {
    if (inputEnabled && passwordInput.enabled && !passwordInput.activeFocus) forcePasswordFocus()
  }

  onPasswordTextChanged: syncPasswordText()
  // Shake on a wrong password, not on initial construction or reset to 0.
  onFailedAttemptsChanged: {
    if (!viewReady) return
    if (failedAttempts > 0 && !Style.reduceMotion) {
      shakeAnimation.restart()
    } else {
      shakeAnimation.stop()
      shakeTransform.x = 0
    }
  }
  onInputEnabledChanged: {
    if (inputEnabled) {
      preview = false
      Qt.callLater(forcePasswordFocus)
    }
  }

  // A VT switch, which the NVIDIA driver forces around every suspend, takes the
  // keyboard away and Qt drops the field's focus with it. Nothing gives it back
  // when the keyboard returns, so typing went nowhere until the field was clicked.
  Window.onActiveFocusItemChanged: Qt.callLater(restorePasswordFocus)
  Component.onCompleted: {
    // The stock preview starts with input disabled for its entire lifetime.
    // Disabling input while a real lock closes must never show this label.
    preview = !inputEnabled
    viewReady = true
    if (loadBackground) syncClock()
    syncPasswordText()
    if (inputEnabled) Qt.callLater(forcePasswordFocus)
  }

  // Measures the masked password at full size; passwordDotScale compares this
  // against the field width to decide how far the dots must shrink to fit.
  TextMetrics {
    id: dotMetrics
    font.family: root.typeface
    font.pixelSize: root.passwordDotFontSize
    font.letterSpacing: root.passwordDotLetterSpacing
    text: "●".repeat(passwordInput.text.length)
  }

  // Align to the next wall-clock minute. A wake also refreshes the clock
  // because a timer may retain time left from before suspend.
  property date now: new Date()
  function syncClock() {
    now = new Date()
    minute.interval = 60000 - (now.getTime() % 60000) + 20
    minute.restart()
  }
  onWakeRequested: {
    if (Math.floor(Date.now() / 60000) !== Math.floor(now.getTime() / 60000)) syncClock()
  }
  onLoadBackgroundChanged: {
    if (viewReady && loadBackground) syncClock()
    else if (viewReady) minute.stop()
  }
  Timer {
    id: minute
    onTriggered: root.syncClock()
  }

  Rectangle {
    anchors.fill: parent
    color: gate.colors.paper

    StoneGate {
      id: gate
      anchors.fill: parent
      loaded: root.loadBackground
    }

    Text {
      id: wallTime
      textFormat: Text.PlainText
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.verticalCenter: parent.verticalCenter
      anchors.verticalCenterOffset: -Math.round(gate.frameHeight * 0.047)
      text: Qt.locale(Commons.I18n.formatLocale).toString(root.now, "HH:mm")
      color: gate.colors.ink
      font.family: root.typeface
      font.pixelSize: Math.round(Math.min(gate.gap * .20, 65 * gate.unit))
      font.weight: Font.Normal
      font.letterSpacing: Math.round(gate.unit * 1.0)
      font.hintingPreference: Font.PreferNoHinting
    }

    Text {
      id: wallDate
      textFormat: Text.PlainText
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.verticalCenter: parent.verticalCenter
      anchors.verticalCenterOffset: Math.round(gate.frameHeight * 0.012)
      text: Qt.locale(Commons.I18n.formatLocale).toString(root.now, "dddd, d MMMM").toLocaleUpperCase()
      color: gate.colors.detail
      font.family: root.typeface
      font.pixelSize: Math.max(10, Math.round(13 * gate.unit))
      font.letterSpacing: 1.6 * gate.unit
      horizontalAlignment: Text.AlignHCenter
      width: gate.gap * .87
      minimumPixelSize: 9
      fontSizeMode: Text.HorizontalFit
      elide: Text.ElideRight
    }

    MouseArea {
      anchors.fill: parent
      enabled: root.inputEnabled
      hoverEnabled: true
      onClicked: { root.wakeRequested(); root.forcePasswordFocus() }
      onPositionChanged: root.wakeRequested()
    }

    Text {
      visible: root.preview
      anchors.centerIn: inputField
      width: gate.gap * .91
      textFormat: Text.PlainText
      text: qsTr("PREVIEW · SESSION UNLOCKED\nClick to dismiss")
      horizontalAlignment: Text.AlignHCenter
      font.family: root.typeface
      font.pixelSize: root.fieldFontSize
      fontSizeMode: Text.HorizontalFit
      minimumPixelSize: 9
      color: gate.colors.ink
    }

    Item {
      id: inputField
      visible: root.inputEnabled
      width: root.fieldWidth
      height: root.fieldHeight
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.verticalCenter: parent.verticalCenter
      anchors.verticalCenterOffset: Math.round(gate.frameHeight * 0.094)
      readonly property color tint: root.errorState ? gate.colors.warning : root.authenticatingPassword || passwordInput.text.length > 0 ? gate.colors.ink : gate.colors.detail
      readonly property int inset: Math.round(Math.max(14, 18 * gate.unit))
      clip: true

      // A pair of square-bracket glyphs is all the field needs.
      Repeater {
        model: ["[", "]"]
        Text {
          required property int index
          required property string modelData
          LayoutMirroring.enabled: false
          x: index === 0 ? 0 : inputField.width - width
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: modelData
          color: inputField.tint
          font.family: root.typeface
          font.pixelSize: Math.round(root.fieldFontSize * 1.38)
        }
      }

      transform: Translate {
        id: shakeTransform

        // A head shaking no: four swings that die down, 250ms in all.
        SequentialAnimation on x {
          id: shakeAnimation
          running: false
          NumberAnimation { to: -14; duration: Style.duration(45); easing.type: Easing.OutQuad }
          NumberAnimation { to: 12; duration: Style.duration(65); easing.type: Easing.InOutSine }
          NumberAnimation { to: -8; duration: Style.duration(55); easing.type: Easing.InOutSine }
          NumberAnimation { to: 4; duration: Style.duration(45); easing.type: Easing.InOutSine }
          NumberAnimation { to: 0; duration: Style.duration(40); easing.type: Easing.OutQuad }
        }
      }

      TextInput {
        id: passwordInput
        anchors.fill: parent
        anchors.topMargin: 0
        // Reserve the fingerprint icon's width on both sides so the centered
        // dots stay symmetric and never slide under the icon as they grow.
        anchors.rightMargin: inputField.inset + root.fingerprintReserve
        anchors.bottomMargin: 0
        anchors.leftMargin: inputField.inset + root.fingerprintReserve
        verticalAlignment: TextInput.AlignVCenter
        horizontalAlignment: TextInput.AlignHCenter
        activeFocusOnPress: true
        clip: true
        enabled: root.inputEnabled && !root.authenticatingPassword
        readOnly: root.authenticatingPassword
        echoMode: TextInput.Password
        passwordCharacter: "\u25CF"
        passwordMaskDelay: 0
        color: gate.colors.ink
        selectionColor: gate.colors.selection
        selectedTextColor: gate.colors.selectedText
        font.family: root.typeface
        font.pixelSize: text.length > 0 ? Math.max(1, Math.floor(root.passwordDotFontSize * root.passwordDotScale)) : root.fieldFontSize
        font.letterSpacing: text.length > 0 ? root.passwordDotLetterSpacing * root.passwordDotScale : 0
        cursorVisible: activeFocus && root.showPasswordCursor && text.length > 0
        cursorDelegate: Rectangle {
          width: 2
          color: gate.colors.ink
          visible: passwordInput.cursorVisible
        }

        onTextChanged: {
          if (!root.syncingPasswordText) root.passwordTextEdited(text)
          if (text.length > 0) {
            root.wakeRequested()
          }
          if (text.length > 0 && root.failureMessage.length > 0) root.clearFailureRequested()
        }

        onAccepted: {
          var submitted = root.passwordText
          root.passwordTextEdited("")
          if (submitted.length > 0) root.submitPassword(submitted)
        }

        Keys.onPressed: function(event) {
          root.wakeRequested()
          if (event.isAutoRepeat && root.dropsAutoRepeat(event.key)) {
            event.accepted = true
            return
          }
          if (event.key === Qt.Key_Escape || (event.modifiers & Qt.ControlModifier && event.key === Qt.Key_U)) {
            root.passwordTextEdited("")
            event.accepted = true
          }
        }
      }

      Text {
        textFormat: Text.PlainText
        anchors.fill: passwordInput
        text: root.authenticatingPassword ? Commons.I18n.t("lock.checking") : (root.failureMessage.length > 0 ? root.failureMessage : root.placeholderText)
        visible: passwordInput.text.length === 0
        color: root.authenticatingPassword ? gate.colors.ink : (root.failureMessage.length > 0 ? gate.colors.warning : gate.colors.prompt)
        font.family: root.typeface
        font.pixelSize: root.fieldFontSize
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 10
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
      }

      // Fingerprint hint pinned inside the field's right edge when a sensor is
      // enrolled, so the user knows they can touch to unlock instead of typing.
      // Matches hyprlock, which draws its fingerprint icon in the same spot.
      // A reader the shell cannot reach crosses out rather than disappears, so
      // it stops inviting touches that can never unlock.
      Text {
        id: fingerprintIcon
        objectName: "fingerprintIndicator"
        textFormat: Text.PlainText
        anchors.right: parent.right
        anchors.rightMargin: inputField.inset
        anchors.verticalCenter: parent.verticalCenter
        visible: root.fingerprintConfigured
        text: root.fingerprintUnavailable ? "󰺱" : "󰈷"
        color: root.fingerprintUnavailable ? gate.colors.warning : gate.colors.prompt
        font.family: root.typeface
        font.pixelSize: Math.round(root.fieldFontSize * 1.1)
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
      }
    }

    // The crossed-out icon has no meaning to a user who has never seen it — it
    // is not intuitive that it signals a broken reader — so the words carry the
    // explanation and the icon only reinforces it.
    Text {
      objectName: "fingerprintUnavailableNotice"
      textFormat: Text.PlainText
      anchors.top: inputField.bottom
      anchors.topMargin: Math.round(8 * gate.unit)
      anchors.horizontalCenter: inputField.horizontalCenter
      visible: root.inputEnabled && root.fingerprintConfigured && root.fingerprintUnavailable
      text: Commons.I18n.t("lock.fingerprintUnavailable")
      color: gate.colors.warning
      font.family: root.typeface
      width: gate.gap * .91
      wrapMode: Text.Wrap
      font.pixelSize: Math.round(root.fieldFontSize * .87)
      maximumLineCount: 2
      elide: Text.ElideRight
      horizontalAlignment: Text.AlignHCenter
    }
  }
}
