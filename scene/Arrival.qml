import QtQuick

// Desktop-side layer only. It has no input region and no screen capture.
// The opening and the destination travel at different rates. The landscape
// reaches full size before we finish dissolving into the real workspace.
Item {
  id: arrival
  property url wallpaper
  property real travel: 0
  property bool readyAtStart: false
  readonly property real approach: ease(0.02, 0.80, travel)
  readonly property real worldScale: 0.37 + 0.63 * approach
  readonly property real handoff: ease(0.83, 0.998, travel)
  clip: true

  function ease(a, b, value) {
    const p = Math.max(0, Math.min(1, (value - a) / (b - a)))
    return p * p * (3 - 2 * p)
  }

  // While the wallpaper is smaller than the display, keep its margins opaque.
  Rectangle {
    anchors.fill: parent
    color: gate.colors.paper
    visible: arrival.readyAtStart && arrival.travel < 0.81
  }

  // Use the same image request as Omarchy's preloader. A slow or missing
  // wallpaper must never pop into the middle of the flight.
  Image {
    id: landscape
    anchors.fill: parent
    clip: true
    source: width > 0 && height > 0 ? arrival.wallpaper : ""
    sourceSize.width: Math.round(width)
    sourceSize.height: Math.round(height)
    fillMode: Image.PreserveAspectCrop
    asynchronous: true
    cache: true
    smooth: true
    scale: arrival.worldScale
    opacity: arrival.readyAtStart && arrival.travel > 0 ? 1 - arrival.handoff : 0
    onStatusChanged: {
      if (status !== Image.Ready) arrival.readyAtStart = false
      else if (arrival.travel < 0.055) arrival.readyAtStart = true
    }
  }

  StoneGate {
    id: gate
    anchors.fill: parent
    travel: arrival.travel
    worldScale: arrival.readyAtStart ? arrival.worldScale : 1
  }
}
