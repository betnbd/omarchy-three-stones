pragma ComponentBehavior: Bound
import QtQuick

// Decorative layer only. The boot image has no desktop shell or GPU shader
// compiler. Paint the same glyph mask once using Qt Quick's software canvas.
Item {
  id: frame

  property color foreground: "#c0caf5"
  property color accent: "#a8cd76"
  property bool greeting: false
  property string typeface: "monospace"
  readonly property real frameHeight: Math.min(height, width / 0.90)
  readonly property real unit: Math.min(1.55, Math.max(0.66, frameHeight / 960))
  readonly property color detail: Qt.tint(foreground, Qt.alpha(accent, 0.41))

  // Supersample the tiny ASCII strokes up to the original 2160 rows.
  // Typing and progress do not repaint this layer. The native controls
  // remain usable when the image cannot load.
  Canvas {
    anchors.centerIn: parent
    smooth: true
    antialiasing: true
    width: Math.round(Math.min(frame.width / scale, height * 16 / 9))
    height: Math.min(2160, Math.ceil(frame.frameHeight * 1.5))
    scale: height > 0 ? frame.frameHeight / height : 1
    readonly property url mask: Qt.resolvedUrl("stones.png")
    readonly property color tint: frame.detail
    onTintChanged: requestPaint()
    Component.onCompleted: loadImage(mask)
    onImageLoaded: requestPaint()
    onPaint: {
      if (!isImageLoaded(mask)) return
      const ctx = getContext("2d")
      const full = height * 16 / 9
      ctx.globalCompositeOperation = "source-over"
      ctx.clearRect(0, 0, width, height)
      ctx.drawImage(mask, (width - full) / 2, 0, full, height)
      ctx.globalCompositeOperation = "source-in"
      ctx.fillStyle = tint
      ctx.fillRect(0, 0, width, height)
    }
  }

  // Only the real login greeter has a local time zone. Skip the clock at
  // disk unlock and stop the timer as soon as the progress bar takes over.
  Loader {
    anchors.fill: parent
    active: frame.greeting
    sourceComponent: Item {
      id: clock
      property date now: new Date()

      Timer {
        running: true
        interval: 60020 - clock.now.getTime() % 60000
        onTriggered: {
          clock.now = new Date()
          restart()
        }
      }

      Text {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -Math.round(frame.frameHeight * 0.047)
        text: Qt.formatTime(clock.now, "HH:mm")
        textFormat: Text.PlainText
        color: frame.foreground
        font.family: frame.typeface
        font.pixelSize: Math.round(Math.min(frame.frameHeight * .076, 65 * frame.unit))
        font.letterSpacing: Math.round(frame.unit)
        font.hintingPreference: Font.PreferNoHinting
      }

      Text {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: Math.round(frame.frameHeight * 0.012)
        width: frame.frameHeight * .33
        text: Qt.formatDate(clock.now, "dddd, d MMMM").toLocaleUpperCase()
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter
        color: frame.detail
        font.family: frame.typeface
        font.pixelSize: Math.max(10, Math.round(13 * frame.unit))
        font.letterSpacing: 1.6 * frame.unit
        minimumPixelSize: 9
        fontSizeMode: Text.HorizontalFit
        elide: Text.ElideRight
      }
    }
  }
}
