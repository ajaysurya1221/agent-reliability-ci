// The scale as light. A white beam is where the test is still open. Colour outside it: sea green for ship, coral for stop.
// Each glass ring is one round. One WebGL2 context paints every picture on the page. No library, no request.
const Scene = (() => { try { // a graphics chip that fails must not take the rest of the page with it
  const cv = document.createElement("canvas"),
    gl = cv.getContext("webgl2", {antialias: false, preserveDrawingBuffer: true, premultipliedAlpha: false});
  if (!gl) return null;
  const FS = `#version 300 es
precision highp float; out vec4 C; uniform vec2 uO,uS,uEdge; uniform float uR,uB,uK,uDone,uLean,uDown,uD,uG,uQ,uRest,uTop;
// Graded in OKLCH. Both sides share one lightness curve; vividness is matched; each hue stays in its own family.
vec3 lch(float L,float C,float h){ h=radians(h); float a=C*cos(h), b=C*sin(h), l=L+.3963377774*a+.2158037573*b, m=L-.1055613458*a-.0638541728*b, q=L-.0894841775*a-1.291485548*b; l*=l*l; m*=m*m; q*=q*q;
  vec3 r=vec3(4.0767416621*l-3.3077115913*m+.2309699292*q,-1.2684380046*l+2.6097574011*m-.3413193965*q,-.0041960863*l-.7034186147*m+1.707614701*q); r=clamp(r,0.,1.); return mix(12.92*r,1.055*pow(r,vec3(1./2.4))-.055,step(.0031308,r)); }
vec3 grade(float x, bool up){ float L=1.-.355*pow(x,1.12), C=(up?.150:.178)*sin(min(x*1.7,1.5708)); return lch(L,C,up?mix(164.,199.,smoothstep(.25,1.,x)):mix(62.,24.,smoothstep(0.,.85,x))); }
vec3 field(float a, float q){
  float s=abs(a)/uB, side=a>0.?uLean:-uLean, strength=side>0.?mix(uRest,1.,pow(side,2.2)):mix(uRest,uRest*.45,pow(-side,.8)), near=smoothstep(.0,.42,q);
  float hot=.46+.48*exp(-pow((q-uQ)/.23,2.)), x=smoothstep(.93,1.62,s)*(1.-.55*smoothstep(1.8,4.2,s))*hot*(.4+.6*near)*(.5+.5*strength);
  return mix(vec3(1),grade(x,a>0.),pow(near,.75)*strength); }
float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
vec3 shade(vec2 px, out float edge){ vec2 p=px-uO; float f=mix(p.x,p.y,uDown), sd=mix(-p.y,-p.x,uDown), r=length(p), a=atan(sd+1e-4,f), q=r/uR;
  float u=uK*q*q, k=floor(u), q0=sqrt(k/uK), q1=sqrt((k+1.)/uK), t=(q-q0)/(q1-q0), in_=step(q,1.), ran=1.-step(uDone,k+.001), m=abs(a)/uB, side=smoothstep(.95,1.5,m);
  float bend=uG*in_*mix(.20,.12,ran)*smoothstep(.04,.3,q); vec3 c=field(a+sign(a)*bend*(t-.62)*(.5+.9*side), q+uG*in_*(t-.5)*.05);
  float w=(q1-q0)*uR, d0=t*w, d1=(1.-t)*w, wide=min(1.,w/90.); edge=min(d0,d1)*in_+abs(r-uR)*(1.-in_); side*=1.-smoothstep(1.5,2.2,abs(a));
  c+=uG*in_*side*(.24*exp(-d0*.11/wide)+.55*exp(-d0*.8)); vec3 deep=c*mix(vec3(dot(c,vec3(.3,.5,.2))),c,1.25); c=mix(c,max(deep,0.),uG*in_*side*.52*exp(-d1*.06/wide)); c=mix(c,max(deep,0.)*.96,uG*in_*side*.55*exp(-d1*.7));
  float cone=1.-smoothstep(.97,1.03,m); c*=1.-vec3(.050,.036,.028)*uG*in_*cone*exp(-d1*.055/wide)*(.6+.4*wide); return min(c,1.); }
void main(){ vec2 px=vec2(gl_FragCoord.x,uS.y*uD-gl_FragCoord.y)/uD; float e, z; vec3 c=shade(px,e);
  if(e<1.6){ c*=.0; for(int n=0;n<9;n++) c+=shade(px+(vec2(n%3,n/3)-1.)*.34/uD*1.2,z)/9.; }
  c=mix(vec3(1),c,smoothstep(uEdge.x,uEdge.y,mix(px.x,px.y,uDown))*(uTop>0.?mix(.3,1.,smoothstep(0.,uTop*1.6,px.y)):1.)); c+=(hash(gl_FragCoord.xy)-.5)*.045*(1.-min(min(c.r,c.g),c.b)); C=vec4(clamp(c,0.,1.),1); }`;
  const p = gl.createProgram();
  for (const [t, s] of [
    [gl.VERTEX_SHADER, "#version 300 es\nvoid main(){vec2 q=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(q*2.-1.,0,1);}"],
    [gl.FRAGMENT_SHADER, FS],
  ]) {
    const h = gl.createShader(t);
    gl.shaderSource(h, s);
    gl.compileShader(h);
    if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(h));
    gl.attachShader(p, h);
  }
  gl.linkProgram(p);
  gl.useProgram(p);
  const U = (n) => gl.getUniformLocation(p, n),
    at = Object.fromEntries("uO uS uEdge uR uB uK uDone uLean uDown uD uG uQ uRest uTop".split(" ").map((n) => [n, U(n)]));
  // o: {x, y, R, B (radians), K rounds, done, lean -1..1, down, edge:[from, to]}
  return {
    paint(to, o) {
      const w = to.clientWidth,
        h = to.clientHeight;
      if (!w || !h) return;
      if (gl.isContextLost()) return void (to.width = to.width); // the plain colours below show again
      const d = Math.min(1.5, Math.max(1, devicePixelRatio)),
        W = Math.round(w * d),
        H = Math.round(h * d);
      if (cv.width < W || cv.height < H) {
        cv.width = Math.max(cv.width, W);
        cv.height = Math.max(cv.height, H);
      }
      if (to.width !== W || to.height !== H) {
        to.width = W;
        to.height = H;
      }
      gl.viewport(0, cv.height - H, W, H);
      gl.uniform2f(at.uO, o.x, o.y);
      gl.uniform2f(at.uS, w, h + (cv.height - H) / d);
      gl.uniform2f(at.uEdge, ...(o.edge || [-2, -1]));
      gl.uniform1f(at.uR, o.R);
      gl.uniform1f(at.uB, Math.max(0.004, o.B));
      gl.uniform1f(at.uK, o.K);
      gl.uniform1f(at.uDone, o.done);
      gl.uniform1f(at.uLean, o.lean);
      gl.uniform1f(at.uDown, o.down ? 1 : 0);
      gl.uniform1f(at.uD, d);
      gl.uniform1f(at.uG, o.glass ?? 1);
      gl.uniform1f(at.uQ, o.hot ?? 0.6);
      gl.uniform1f(at.uRest, o.rest ?? 0.2);
      gl.uniform1f(at.uTop, o.calm || 0);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      to.getContext("2d").drawImage(cv, 0, 0, W, H, 0, 0, W, H);
    },
  };
} catch { return null; } })();
