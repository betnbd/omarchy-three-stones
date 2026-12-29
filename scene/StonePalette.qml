import QtQuick
import qs.Commons as Commons

// Bind to Omarchy's live palette. Keep every lock surface fully opaque even if
// the theme normally uses a translucent card over a desktop photograph.
QtObject {
  id: palette
  readonly property color paper: solid(Commons.Color.lock.background)
  readonly property color extreme: luminance(paper) > 0.179 ? "#000000" : "#ffffff"
  readonly property color ink: readable(solid(Commons.Color.lock.text), 5.5)
  readonly property color accent: readable(solid(Commons.Color.accent), 3.25)
  readonly property color detail: readable(mix(accent, ink, .27), 4.8)
  readonly property color prompt: readable(mix(ink, detail, .40), 5.0)
  readonly property color warning: readable(solid(Commons.Color.lock.textError), 4.8)
  readonly property color selection: mix(paper, accent, .28)
  readonly property color selectedText: readable(ink, 4.6, selection)

  function solid(c) { return Qt.rgba(c.r, c.g, c.b, 1) }
  function mix(a, b, t) {
    return Qt.rgba(a.r + (b.r-a.r)*t, a.g + (b.g-a.g)*t, a.b + (b.b-a.b)*t, 1)
  }
  function linear(v) { return v <= .04045 ? v / 12.92 : Math.pow((v + .055)/1.055, 2.4) }
  function luminance(c) { return .2126*linear(c.r) + .7152*linear(c.g) + .0722*linear(c.b) }
  function contrast(a, b) {
    const l = luminance(a) + .05, r = luminance(b) + .05
    return Math.max(l/r, r/l)
  }
  // Only adjust theme colors that fall below the requested contrast. Keep
  // their hue by mixing the smallest amount of black or white needed.
  function readable(c, target, surface) {
    const base = surface || paper
    if (contrast(c, base) >= target) return c
    const end = surface ? (luminance(base) > .179 ? Qt.rgba(0,0,0,1) : Qt.rgba(1,1,1,1)) : extreme
    let lo = 0, hi = 1
    for (let i=0; i<8; ++i) {
      const k = (lo+hi)/2
      if (contrast(mix(c,end,k), base) < target) lo=k
      else hi=k
    }
    return mix(c, end, hi)
  }
}
