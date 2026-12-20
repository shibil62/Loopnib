"""Opaque destination, premultiplied source. GPU failures fall back on the same frame."""

import os

import cv2 as cv
import numpy as np

MODES = [
    "Normal",
    "Multiply",
    "Screen",
    "Add",
    "Difference",
    "Overlay",
    "Darken",
    "Lighten",
]


def cpu(dst, src, mode):
    a = src[:, :, 3]
    if mode == "Normal":
        out = cv.add(src, cv.multiply(dst, cv.merge([255 - a] * 4), scale=1 / 255))
        out[:, :, 3] = 255
        return out
    b = dst[:, :, :3].astype("f") / 255
    k = a[:, :, None].astype("f") / 255
    c = src[:, :, :3].astype("f") / np.maximum(1, a[:, :, None])
    if mode == "Multiply":
        m = b * c
    elif mode == "Screen":
        m = 1 - (1 - b) * (1 - c)
    elif mode == "Add":
        m = np.minimum(1, b + c)
    elif mode == "Difference":
        m = np.abs(b - c)
    elif mode == "Overlay":
        m = np.where(b < 0.5, 2 * b * c, 1 - 2 * (1 - b) * (1 - c))
    elif mode == "Darken":
        m = np.minimum(b, c)
    elif mode == "Lighten":
        m = np.maximum(b, c)
    else:
        raise ValueError(mode)
    result = dst.copy()
    result[:, :, :3] = np.rint((b * (1 - k) + m * k) * 255).clip(0, 255)
    return result


class Blender:
    def __init__(self, gpu=False):
        self.ctx = None
        self.status = "CPU"
        self.size = None
        if gpu:
            try:
                import moderngl as gl

                self.ctx = ctx = gl.create_standalone_context(
                    **({"backend": "egl"} if os.name != "nt" else {})
                )
                self.status = ctx.info["GL_RENDERER"]
                prog = ctx.program(
                    vertex_shader="""#version 330
                void main(){
                  vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
                  gl_Position=vec4(p*2.-1.,0.,1.);
                }""",
                    fragment_shader="""#version 330
                uniform sampler2D base,top;
                uniform int mode;
                out vec4 pixel;
                void main(){
                    ivec2 p=ivec2(gl_FragCoord.xy);
                    vec3 b=texelFetch(base,p,0).rgb;
                    vec4 s=texelFetch(top,p,0);
                    vec3 c=s.rgb/max(1./255.,s.a);
                    vec3 m=c;
                    if(mode==1)m=b*c;
                    if(mode==2)m=1.-(1.-b)*(1.-c);
                    if(mode==3)m=min(vec3(1),b+c);
                    if(mode==4)m=abs(b-c);
                    if(mode==5)m=mix(2.*b*c,1.-2.*(1.-b)*(1.-c),step(vec3(.5),b));
                    if(mode==6)m=min(b,c);
                    if(mode==7)m=max(b,c);
                    pixel=vec4(mix(b,m,s.a),1.);
                }""",
                )
                prog["top"] = 1
                self.prog = prog
                self.vao = ctx.vertex_array(prog, [])
            except Exception as exc:
                self.fail(exc)

    def fail(self, exc):
        self.status = "CPU fallback • " + str(exc)[:90]
        self.ctx = None

    def mix(self, b, a, mode):
        if self.ctx:
            try:
                size = b.shape[1], b.shape[0]
                if self.size != size:
                    if self.size:
                        for ob in [self.fbo, *self.tex]:
                            ob.release()
                    self.tex = [self.ctx.texture(size, 4) for i in range(3)]
                    self.fbo = self.ctx.framebuffer([self.tex[2]])
                    self.size = size
                self.fbo.use()
                for i, img in enumerate([b, a]):
                    self.tex[i].write(img)
                    self.tex[i].use(i)
                self.prog["mode"] = MODES.index(mode)
                self.vao.render(vertices=3)
                return (
                    np.frombuffer(self.fbo.read(components=4), dtype="u1")
                    .reshape(b.shape)
                    .copy()
                )
            except Exception as exc:
                self.fail(exc)
        return cpu(b, a, mode)
