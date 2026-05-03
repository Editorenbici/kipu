/**
 * Kipu JS — Carga on-demand de componentes interactivos.
 * Cada componente se carga solo si la página lo necesita.
 */

function loadThreeJS(canvas, scene) {
  const script = document.createElement('script');
  script.type = 'importmap';
  script.textContent = JSON.stringify({
    imports: { three: 'https://cdn.jsdelivr.net/npm/three@0.160/build/three.module.js' }
  });
  document.head.appendChild(script);

  import('three').then(THREE => {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setSize(canvas.parentElement.clientWidth, 400);
    // Placeholder — cada página puede sobreescribir esta función
    window._kipuThreeReady && window._kipuThreeReady(THREE, renderer, canvas);
  });
}

function loadRive(canvas, src) {
  const script = document.createElement('script');
  script.src = 'https://cdn.jsdelivr.net/npm/@rive-app/canvas@2';
  script.onload = () => {
    new rive.Rive({ src, canvas, autoplay: true });
  };
  document.head.appendChild(script);
}

// Auto-detect components on page load
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.kipu-threejs canvas').forEach(c => {
    const scene = c.parentElement.dataset.scene || 'default';
    loadThreeJS(c, scene);
  });

  document.querySelectorAll('.kipu-rive canvas').forEach(c => {
    const src = c.dataset.rive;
    if (src) loadRive(c, src);
  });
});
