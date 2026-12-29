#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float travel;
    vec2 viewport;
    float worldScale;
    vec4 paper;
    vec4 ink;
    vec4 accent;
} u;
layout(binding = 1) uniform sampler2D source;

// The mask contains only glyph coverage and the faint ambient light.
// Low relief picks up theme color, exposed edges use the foreground.
vec3 stone(float cover) {
    float pigment = .64 * (1. - smoothstep(.36, 1., cover));
    vec3 rock = mix(u.ink.rgb, u.accent.rgb, pigment);
    return mix(u.paper.rgb, rock, cover);
}

// A camera pushes through the opening. The far side of the stone jambs
// recedes more slowly than the front, keeping their inner faces in view.
void main() {
    vec2 pixel = (qt_TexCoord0 - .5) * u.viewport;
    float t = u.travel;
    float z = t * (0.49 + 0.64*t);
    float nearZ = max(.04, 1.0-z);
    float farZ = max(.07, 1.0-z/1.15);
    vec2 uv = pixel * nearZ + .5;
    float coverage = texture(source,uv).a;
    vec3 plate = stone(coverage);
    if (t < .0001) {
        fragColor = vec4(plate,1.) * u.qt_Opacity;
        return;
    }

    // Signed distances to the rectangular openings on both faces.
    vec2 frame = vec2(.109,.224);
    vec2 nearPoint = vec2(abs(pixel.x), -pixel.y) * nearZ;
    vec2 farPoint  = vec2(abs(pixel.x), -pixel.y) * farZ;
    float front = max(nearPoint.x - frame.x, (nearPoint.y - frame.y)*.5625);
    float back = max(farPoint.x - frame.x, (farPoint.y - frame.y)*.5625);
    float ground = smoothstep(.275, .305, pixel.y*farZ);
    front = max(front,(pixel.y*nearZ-.315)*.5625);
    back = max(back,(pixel.y*farZ-.315)*.5625);
    float side = (1.-smoothstep(-.004,.002,front)) * smoothstep(0.,.003,back);
    vec2 stoneUv = uv;
    if (farPoint.x/frame.x > farPoint.y/frame.y)
        stoneUv.x = .5 + sign(pixel.x)*(.119 + .88*back);
    else
        stoneUv.y = .261 - back*1.38;
    float reveal = texture(source,stoneUv).a;
    float face = side*(1.-ground)*smoothstep(.01,.22,t);
    float relief = mix(coverage, .85*reveal, face);
    plate = mix(plate,stone(.85*reveal),face);

    // Reflected color along the opening also works on light backgrounds.
    float glow = smoothstep(.0,.19,t)*(1.-smoothstep(.66,.96,t));
    float rim = exp(-abs(front)*55.);
    float mark = smoothstep(.05,.56,relief);
    vec3 gleam = mix(u.accent.rgb, u.ink.rgb, .25);
    plate = mix(plate,gleam,glow * (rim*(.065+.60*mark) + .075*mark));
    // Soft light at the threshold. Transparent pixels reveal the real desktop.
    // First the far landscape appears, set well back from the stone. Feather
    // the top and bottom of that plane where it meets the dark opening.
    vec2 edge = abs(qt_TexCoord0 - .5) * 2.0 / u.worldScale;
    float mist = 1.0 - smoothstep(.60,.997,max(edge.x,edge.y));
    float through = 1.0 - smoothstep(-.022,.003,back);
    float opening = through * mix(mist,1.0,smoothstep(.8,.93,t));
    float aperture = opening * smoothstep(.0,.29,t);
    float alpha = (1.-aperture)*(1.-smoothstep(.79,.91,t));
    fragColor = vec4(plate*alpha,alpha) * u.qt_Opacity;
}
