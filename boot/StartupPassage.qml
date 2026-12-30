import QtQuick
import qs.Commons as Commons

// Desktop only. Before the reveal, draw the same opaque frame as the boot
// prompt. After it, Arrival lets the live desktop show through its opening.
Item {
  id: entry
  required property real progress
  required property bool showProgress
  required property real splashUnit
  required property real travel
  required property url wallpaper
  required property bool animate
  clip: true

  // The simple fade needs only the static frame.
  Loader {
    anchors.fill: parent
    active: entry.animate
    sourceComponent: Arrival {
      wallpaper: entry.wallpaper
      travel: entry.travel
    }
  }

  Rectangle {
    anchors.fill: parent
    color: Commons.Color.splashBackground
    opacity: Math.max(0, 1 - entry.travel * 12)
    visible: opacity > 0

    StoneFrame {
      id: frame
      anchors.fill: parent
      foreground: Commons.Color.splashForeground
      accent: Commons.Color.splashAccent
    }

    // Match the early prompt's progress track at its output scale.
    Rectangle {
      visible: entry.showProgress
      anchors.centerIn: parent
      anchors.verticalCenterOffset: Math.round(frame.frameHeight * .094)
      width: Math.round(Math.min(300 * entry.splashUnit, frame.frameHeight * .30))
      height: Math.max(3 * entry.splashUnit, Math.round(frame.frameHeight / 210))
      color: Qt.tint(Commons.Color.splashBackground, Qt.alpha(frame.foreground, .12))
      Rectangle {
        width: Math.max(1, Math.round(parent.width * entry.progress))
        height: parent.height
        color: frame.foreground
      }
    }
  }
}
