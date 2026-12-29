import QtQuick

// Art coordinates define the clear space between the two stones. The
// transparent margins can be cropped or extended without cropping stone.
Item {
  id: stage
  property bool loaded: true
  property real travel: 0
  property real worldScale: 1
  readonly property StonePalette colors: StonePalette {}
  readonly property real frameHeight: Math.min(height, width / 0.90)
  readonly property real frameWidth: frameHeight * (16 / 9)
  readonly property real gap: frameHeight * 0.38
  readonly property real unit: Math.min(1.55, Math.max(0.66, frameHeight / 960))
  readonly property bool hardware: GraphicsInfo.api !== GraphicsInfo.Software
  readonly property bool useShader: hardware && pass.status !== ShaderEffect.Error
  readonly property url maskUrl: Qt.resolvedUrl("stones.png")
  clip: true
  LayoutMirroring.enabled: false
  LayoutMirroring.childrenInherit: false

  Image {
    id: plate
    anchors.centerIn: parent
    width: stage.frameWidth
    height: stage.frameHeight
    source: stage.loaded && stage.useShader ? stage.maskUrl : ""
    cache: true
    smooth: true
    mipmap: true
    visible: false
  }

  // The lock uses only the opaque, stationary branch (travel == 0).
  // The desktop overlay uses the same mask and palette throughout the flight.
  ShaderEffect {
    id: pass
    anchors.fill: parent
    visible: stage.loaded && stage.useShader && plate.status === Image.Ready
    property var source: plate
    property real travel: stage.travel
    property real worldScale: stage.worldScale
    property color paper: stage.colors.paper
    property color ink: stage.colors.ink
    property color accent: stage.colors.accent
    property vector2d viewport: Qt.vector2d(width / Math.max(1, stage.frameWidth),
                                          height / Math.max(1, stage.frameHeight))
    fragmentShader: stage.hardware ? Qt.resolvedUrl("passage.frag.qsb") : ""
  }

  // Software scene graphs can tint the same coverage mask with source-in.
  // Cache the painting so the fallback zoom never repaints the text per frame.
  Loader {
    anchors.fill: parent
    active: stage.loaded && !stage.useShader
    sourceComponent: Rectangle {
      color: stage.colors.paper
      opacity: Math.max(0, 1 - 1.4 * stage.travel)
      Canvas {
        id: flat
        anchors.centerIn: parent
        width: stage.frameWidth
        height: stage.frameHeight
        scale: 1 / (1 - 0.83 * stage.travel)
        property color tint: stage.colors.mix(stage.colors.ink, stage.colors.accent, .41)
        onTintChanged: requestPaint()
        Component.onCompleted: loadImage(stage.maskUrl)
        onImageLoaded: requestPaint()
        onPaint: {
          if (!isImageLoaded(stage.maskUrl)) return
          let ctx = getContext("2d")
          ctx.globalCompositeOperation = "source-over"
          ctx.clearRect(0,0,width,height)
          ctx.drawImage(stage.maskUrl,0,0,width,height)
          ctx.globalCompositeOperation = "source-in"
          ctx.fillStyle = tint
          ctx.fillRect(0,0,width,height)
        }
      }
    }
  }
}
