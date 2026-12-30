import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.Commons

// Service.qml retains both Omarchy PAM flows. Only wallpaper loading differs.
// Observe only its status events. There is no alternate way to unlock and no
// delay in releasing the session lock. Motion lives entirely on the desktop.
Service {
  id: service
  Component.onCompleted: console.log("Three Stones 1.3.2 loaded")

  // The passage can run independently of the desktop's window effects.
  // This preference is live, and contains only on, off, or system.
  WatchedFile {
    id: preference
    path: Quickshell.env("HOME") + "/.config/omarchy/three-stones-motion"
  }
  readonly property string motion: preference.text.trim().toLowerCase()
  readonly property int passageTime: motion === "off" ? 0 : motion === "system" ? Style.duration(1100) : 1100
  property bool curtain: false
  property real distance: 0

  // The stock preview is a desktop overlay. Close it as soon as locking
  // starts and reject preview requests until the session is unlocked.
  Connections {
    target: service
    function onSessionLockedChanged() {
      if (service.sessionLocked) service.previewVisible = false
    }
    function onPreviewVisibleChanged() {
      if (service.previewVisible && service.sessionLocked) service.previewVisible = false
    }
  }

  function clearCurtain() {
    journey.stop()
    cutoff.stop()
    curtain = false
    distance = 0
  }

  onLastEventChanged: {
    if (lastEvent === "secure=true") {
      clearCurtain()
      // Pre-map the non-interactive layer behind the compositor's secure surface.
      if (passageTime > 0) curtain = true
    } else if (lastEvent === "unlocked" && curtain) {
      if (passageTime < 1) clearCurtain()
      else {
        cutoff.restart()
        journey.start()
      }
    } else if (lastEvent === "lock-requested") {
      clearCurtain()
    } else if (lastEvent === "secure=false" || lastEvent === "session-locked=false") {
      // A compositor-side dismissal without the success event skips the effect.
      Qt.callLater(function() {
        if (!service.currentlyLocked() && !journey.running) service.clearCurtain()
      })
    }
  }

  NumberAnimation {
    id: journey
    target: service
    property: "distance"
    from: 0
    to: 1
    duration: service.passageTime
    easing.type: Easing.Bezier
    easing.bezierCurve: [0.30, 0.32, 0.60, 0.91, 1, 1]
    onFinished: service.clearCurtain()
  }

  Timer {
    id: cutoff
    interval: 1550
    onTriggered: service.clearCurtain()
  }

  // Prime Arrival while the lock surfaces are being prepared. Release the
  // hidden images on unlock so idle desktops don't retain a second wallpaper.
  Variants {
    model: service.lockRequested && service.passageTime > 0 ? Quickshell.screens : []
    Image {
      required property var modelData
      visible: false
      source: modelData.width > 0 && modelData.height > 0 ? service.lockWallpaperUrl : ""
      sourceSize.width: modelData.width
      sourceSize.height: modelData.height
      fillMode: Image.PreserveAspectCrop
      asynchronous: true
      cache: true
    }
  }

  Variants {
    model: service.curtain ? Quickshell.screens : []
    PanelWindow {
      required property var modelData
      screen: modelData
      anchors { top: true; bottom: true; left: true; right: true }
      color: "transparent"
      exclusionMode: ExclusionMode.Ignore
      WlrLayershell.namespace: "three-stones-passage"
      WlrLayershell.layer: WlrLayer.Overlay
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
      mask: Region {}
      Arrival {
        anchors.fill: parent
        wallpaper: service.lockWallpaperUrl
        travel: service.distance
      }
    }
  }
}
