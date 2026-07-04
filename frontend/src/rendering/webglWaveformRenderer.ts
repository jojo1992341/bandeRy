/**
 * rendering/webglWaveformRenderer.ts
 *
 * Moteur de rendu GPU (WebGL) pour la timeline : dessine la waveform
 * audio directement sur le GPU, ce qui permet de tenir 60fps même avec
 * des dizaines de milliers de points et un défilement continu.
 *
 * Séparé de React : classe autonome pilotée impérativement par le
 * composant Timeline (via useEffect), pour un contrôle fin du cycle de
 * rendu (requestAnimationFrame) sans re-render React inutile.
 */

const VERTEX_SHADER_SOURCE = `
  attribute vec2 aPosition;
  uniform vec2 uResolution;
  uniform float uScrollX;
  uniform float uPixelsPerSecond;

  void main() {
    // aPosition.x est un temps en secondes, aPosition.y une amplitude [-1, 1]
    float screenX = (aPosition.x * uPixelsPerSecond) - uScrollX;
    float clipX = (screenX / uResolution.x) * 2.0 - 1.0;
    float clipY = aPosition.y; // amplitude déjà dans [-1, 1]
    gl_Position = vec4(clipX, clipY, 0.0, 1.0);
  }
`;

const FRAGMENT_SHADER_SOURCE = `
  precision mediump float;
  uniform vec4 uColor;
  void main() {
    gl_FragColor = uColor;
  }
`;

function compileShader(gl: WebGLRenderingContext, type: number, source: string): WebGLShader {
  const shader = gl.createShader(type);
  if (!shader) throw new Error("Impossible de créer le shader WebGL.");
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const info = gl.getShaderInfoLog(shader);
    gl.deleteShader(shader);
    throw new Error(`Erreur de compilation shader: ${info}`);
  }
  return shader;
}

export class WebglWaveformRenderer {
  private gl: WebGLRenderingContext;
  private program: WebGLProgram;
  private positionBuffer: WebGLBuffer;
  private aPositionLoc: number;
  private uResolutionLoc: WebGLUniformLocation;
  private uScrollXLoc: WebGLUniformLocation;
  private uPixelsPerSecondLoc: WebGLUniformLocation;
  private uColorLoc: WebGLUniformLocation;
  private vertexCount = 0;

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext("webgl", { antialias: true, alpha: true });
    if (!gl) {
      throw new Error("WebGL non disponible sur ce système.");
    }
    this.gl = gl;

    const vertexShader = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER_SOURCE);
    const fragmentShader = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER_SOURCE);

    const program = gl.createProgram();
    if (!program) throw new Error("Impossible de créer le programme WebGL.");
    gl.attachShader(program, vertexShader);
    gl.attachShader(program, fragmentShader);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      throw new Error(`Erreur de link du programme WebGL: ${gl.getProgramInfoLog(program)}`);
    }
    this.program = program;

    const positionBuffer = gl.createBuffer();
    if (!positionBuffer) throw new Error("Impossible de créer le buffer WebGL.");
    this.positionBuffer = positionBuffer;

    this.aPositionLoc = gl.getAttribLocation(program, "aPosition");
    this.uResolutionLoc = this.getUniform("uResolution");
    this.uScrollXLoc = this.getUniform("uScrollX");
    this.uPixelsPerSecondLoc = this.getUniform("uPixelsPerSecond");
    this.uColorLoc = this.getUniform("uColor");
  }

  private getUniform(name: string): WebGLUniformLocation {
    const loc = this.gl.getUniformLocation(this.program, name);
    if (!loc) throw new Error(`Uniform introuvable: ${name}`);
    return loc;
  }

  /** Charge les pics de waveform (min/max par bucket) sous forme de triangle strip. */
  setWaveformPeaks(peaks: Float32Array, bucketsPerSecond: number): void {
    const gl = this.gl;
    const bucketCount = peaks.length / 2;
    const vertices = new Float32Array(bucketCount * 4); // 2 points (min,max) par bucket, x+y chacun

    for (let i = 0; i < bucketCount; i++) {
      const t = i / bucketsPerSecond;
      const min = peaks[i * 2];
      const max = peaks[i * 2 + 1];
      vertices[i * 4] = t;
      vertices[i * 4 + 1] = min;
      vertices[i * 4 + 2] = t;
      vertices[i * 4 + 3] = max;
    }

    gl.bindBuffer(gl.ARRAY_BUFFER, this.positionBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
    this.vertexCount = bucketCount * 2;
  }

  render(
    scrollX: number,
    pixelsPerSecond: number,
    color: [number, number, number, number] = [0.2, 0.85, 0.6, 1.0]
  ): void {
    const gl = this.gl;
    const dpr = window.devicePixelRatio || 1;
    const displayWidth = Math.floor(this.canvas.clientWidth * dpr);
    const displayHeight = Math.floor(this.canvas.clientHeight * dpr);

    if (this.canvas.width !== displayWidth || this.canvas.height !== displayHeight) {
      this.canvas.width = displayWidth;
      this.canvas.height = displayHeight;
    }

    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);

    if (this.vertexCount === 0) return;

    gl.useProgram(this.program);

    gl.bindBuffer(gl.ARRAY_BUFFER, this.positionBuffer);
    gl.enableVertexAttribArray(this.aPositionLoc);
    gl.vertexAttribPointer(this.aPositionLoc, 2, gl.FLOAT, false, 0, 0);

    gl.uniform2f(this.uResolutionLoc, this.canvas.width, this.canvas.height);
    gl.uniform1f(this.uScrollXLoc, scrollX * dpr);
    gl.uniform1f(this.uPixelsPerSecondLoc, pixelsPerSecond * dpr);
    gl.uniform4f(this.uColorLoc, color[0], color[1], color[2], color[3]);

    gl.drawArrays(gl.TRIANGLE_STRIP, 0, this.vertexCount);
  }

  dispose(): void {
    const gl = this.gl;
    gl.deleteBuffer(this.positionBuffer);
    gl.deleteProgram(this.program);
  }
}
