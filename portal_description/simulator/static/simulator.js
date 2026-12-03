/* URDF kinematics and mesh viewing only. No robot or ctrlX connection. */
const viewport = document.getElementById('viewport');
const viewerStatus = document.getElementById('viewer-status');
const apiStatus = document.getElementById('api-status');
const controlPanel = document.getElementById('joint-controls');

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xe5e8e4);
const camera = new THREE.PerspectiveCamera(45, 1, 0.05, 200);
camera.up.set(0, 0, 1); // URDF uses Z up.
camera.position.set(13, -17, 11);
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputEncoding = THREE.sRGBEncoding;
viewport.appendChild(renderer.domElement);
const controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0, 1.6);
controls.enableDamping = true;
controls.update();
scene.add(new THREE.AmbientLight(0xffffff, 0.7));
const sun = new THREE.DirectionalLight(0xffffff, 0.85);
sun.position.set(8, -8, 15);
scene.add(sun);
const fill = new THREE.DirectionalLight(0xf4eee2, 0.35);
fill.position.set(-7, 9, 6);
scene.add(fill);
const grid = new THREE.GridHelper(20, 40, 0xa2aaa6, 0xc6ceca);
grid.rotation.x = Math.PI / 2;
scene.add(grid);
const axes = new THREE.AxesHelper(1);
scene.add(axes);

const stlLoader = new THREE.STLLoader();
const linkGroups = new Map();
const movingJoints = new Map();
const sliderViews = new Map();
let jointInfo = {};
let jointPositions = {};
let homePositions = {};
let pending = {};
let sending = false;
let isRvizMode = false;
let syncing = false;

function direct(parent, name) {
  return Array.from(parent.children).find(child => child.tagName === name) || null;
}

function vector(text, defaults = [0, 0, 0]) {
  if (!text) return defaults;
  const parsed = text.trim().split(/\s+/).map(Number);
  return parsed.length === 3 && parsed.every(Number.isFinite) ? parsed : defaults;
}

function applyOrigin(object, element) {
  const origin = direct(element, 'origin');
  if (!origin) return;
  object.position.fromArray(vector(origin.getAttribute('xyz')));
  const [roll, pitch, yaw] = vector(origin.getAttribute('rpy'));
  object.rotation.set(roll, pitch, yaw, 'ZYX'); // URDF Rz(yaw) * Ry(pitch) * Rx(roll).
}

function materialFor(visual, namedMaterials) {
  const material = direct(visual, 'material');
  const definition = direct(material || document.createElement('material'), 'color')
    || namedMaterials.get(material && material.getAttribute('name'));
  const rgba = definition ? (definition.getAttribute('rgba') || '').split(/\s+/).map(Number) : [];
  const [r, g, b, a] = rgba.length === 4 ? rgba : [0.58, 0.63, 0.67, 1];
  return new THREE.MeshStandardMaterial({
    color: material && material.getAttribute('name') === 'steel_gray'
      ? new THREE.Color(0x68716d) : new THREE.Color(r, g, b),
    metalness: 0.25,
    roughness: 0.72,
    transparent: a < 1,
    opacity: a,
    side: THREE.DoubleSide
  });
}

function assetUrl(uri) {
  const match = /^package:\/\/([^/]+)\/(.+)$/.exec(uri || '');
  if (!match) throw new Error(`Unsupported mesh URI: ${uri}`);
  return `/assets/${encodeURIComponent(match[1])}/${match[2].split('/').map(encodeURIComponent).join('/')}`;
}

function loadVisual(link, visual, namedMaterials) {
  const originGroup = new THREE.Group();
  applyOrigin(originGroup, visual);
  link.add(originGroup);
  const geometry = direct(visual, 'geometry');
  if (!geometry) return Promise.resolve();
  const box = direct(geometry, 'box');
  if (box) {
    const [x, y, z] = vector(box.getAttribute('size'), [0.1, 0.1, 0.1]);
    originGroup.add(new THREE.Mesh(new THREE.BoxGeometry(x, y, z), materialFor(visual, namedMaterials)));
    return Promise.resolve();
  }
  const mesh = direct(geometry, 'mesh');
  if (!mesh) return Promise.resolve();
  const uri = mesh.getAttribute('filename');
  // The UR20 collision STLs have the same origins as its visual DAEs. They
  // load quickly and give this small browser viewer a stable offline model.
  const previewUri = uri.startsWith('package://ur_description/') && uri.endsWith('.dae')
    ? uri.replace('/visual/', '/collision/').replace(/\.dae$/, '.stl') : uri;
  const url = assetUrl(previewUri);
  const scale = vector(mesh.getAttribute('scale'), [1, 1, 1]);
  const meshGroup = new THREE.Group();
  meshGroup.scale.fromArray(scale);
  originGroup.add(meshGroup);
  return new Promise((resolve, reject) => {
    if (url.toLowerCase().endsWith('.stl')) {
      stlLoader.load(url, stl => {
        const material = uri.endsWith('.dae')
          ? new THREE.MeshStandardMaterial({ color: 0x505c58, metalness: 0.25, roughness: 0.7, side: THREE.DoubleSide })
          : materialFor(visual, namedMaterials);
        meshGroup.add(new THREE.Mesh(stl, material));
        resolve();
      }, undefined, reject);
    } else {
      reject(new Error(`Unsupported mesh format: ${url}`));
    }
  });
}

async function buildRobot(xml) {
  viewerStatus.textContent = 'Parsing URDF…';
  const parsed = new DOMParser().parseFromString(xml, 'application/xml');
  if (parsed.querySelector('parsererror')) throw new Error('URDF XML could not be parsed');
  const robot = parsed.documentElement;
  const elements = Array.from(robot.children);
  const namedMaterials = new Map();
  elements.filter(el => el.tagName === 'material').forEach(el => {
    const color = direct(el, 'color');
    if (color) namedMaterials.set(el.getAttribute('name'), color);
  });
  const loads = [];
  viewerStatus.textContent = 'Creating links…';
  elements.filter(el => el.tagName === 'link').forEach(el => {
    const link = new THREE.Group();
    link.name = el.getAttribute('name');
    linkGroups.set(link.name, link);
    Array.from(el.children).filter(child => child.tagName === 'visual').forEach(visual => {
      loads.push(loadVisual(link, visual, namedMaterials));
    });
  });
  elements.filter(el => el.tagName === 'joint').forEach(el => {
    const parent = direct(el, 'parent');
    const child = direct(el, 'child');
    if (!parent || !child) return;
    const parentLink = linkGroups.get(parent.getAttribute('link'));
    const childLink = linkGroups.get(child.getAttribute('link'));
    if (!parentLink || !childLink) return;
    const frame = new THREE.Group();
    applyOrigin(frame, el);
    parentLink.add(frame);
    const motion = new THREE.Group();
    frame.add(motion);
    motion.add(childLink);
    const type = el.getAttribute('type');
    if (type !== 'fixed') {
      const axisTag = direct(el, 'axis');
      const axis = new THREE.Vector3().fromArray(vector(axisTag && axisTag.getAttribute('xyz'), [1, 0, 0])).normalize();
      movingJoints.set(el.getAttribute('name'), { type, axis, motion });
    }
  });
  const root = linkGroups.get('world');
  if (!root) throw new Error('URDF has no world link');
  scene.add(root);
  viewerStatus.textContent = `Loading ${loads.length} visuals…`;
  const outcomes = await Promise.allSettled(loads);
  const errors = outcomes.filter(result => result.status === 'rejected');
  viewerStatus.textContent = errors.length
    ? `${outcomes.length - errors.length} meshes loaded · ${errors.length} failed (see console)`
    : `${outcomes.length} visuals loaded`;
  errors.forEach(result => console.error('Mesh loading failed:', result.reason));
}

function formatted(name, value) {
  return jointInfo[name]?.type === 'prismatic'
    ? `${value.toFixed(3)} m` : `${(value * 180 / Math.PI).toFixed(1)}°`;
}

function setTarget(name, value) {
  const view = sliderViews.get(name);
  if (!view) return;
  view.slider.value = jointInfo[name].type === 'prismatic' ? value : value * 180 / Math.PI;
  view.target.textContent = `Target ${formatted(name, value)}`;
}

function setJoint(name, value, syncSlider = true) {
  jointPositions[name] = value;
  const joint = movingJoints.get(name);
  const type = joint ? joint.type : jointInfo[name]?.type;
  if (joint) {
    if (joint.type === 'prismatic') joint.motion.position.copy(joint.axis).multiplyScalar(value);
    else joint.motion.quaternion.setFromAxisAngle(joint.axis, value);
  }
  const view = sliderViews.get(name);
  if (view) {
    const shown = type === 'prismatic' ? value : value * 180 / Math.PI;
    if (syncSlider) view.slider.value = shown;
    view.value.textContent = type === 'prismatic' ? `${shown.toFixed(3)} m` : `${shown.toFixed(1)}°`;
  }
}

async function syncState() {
  if (!isRvizMode || syncing) return;
  syncing = true;
  try {
    const response = await fetch('/api/state');
    if (!response.ok) throw new Error('RViz state request failed');
    const state = await response.json();
    Object.entries(state.positions).forEach(([name, value]) => setJoint(name, value, false));
    Object.entries(state.targets).forEach(([name, value]) => {
      const view = sliderViews.get(name);
      if (view) view.target.textContent = `Target ${formatted(name, value)}`;
    });
    document.getElementById('mode-label').textContent = state.connected
      ? 'RViz linked · simulation only' : 'Waiting for RViz · simulation only';
    const differs = Object.keys(state.targets).some(name =>
      Math.abs(state.targets[name] - state.positions[name]) > 0.003);
    apiStatus.textContent = !state.connected ? 'Waiting for collision guard joint states'
      : differs ? 'Target differs from accepted pose; collision guard may be limiting motion'
        : 'RViz and browser show the same accepted pose';
    apiStatus.classList.remove('error');
  } catch (error) {
    apiStatus.textContent = error.message;
    apiStatus.classList.add('error');
  } finally {
    syncing = false;
  }
}

async function sendPending() {
  if (sending) return;
  sending = true;
  while (Object.keys(pending).length) {
    const batch = pending;
    pending = {};
    try {
      const response = await fetch('/api/state', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ positions: batch })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'State update failed');
      apiStatus.textContent = isRvizMode ? 'Target sent to RViz collision guard' : 'Simulated state saved';
    } catch (error) {
      apiStatus.textContent = error.message;
      apiStatus.classList.add('error');
    }
  }
  sending = false;
}

function jointRow(name, info) {
  const linear = info.type === 'prismatic';
  const toDisplay = value => linear ? value : value * 180 / Math.PI;
  const row = document.createElement('div');
  row.className = 'joint-row';
  const line = document.createElement('div');
  line.className = 'joint-line';
  const title = document.createElement('span');
  title.className = 'joint-name';
  title.textContent = name.replace(/^ur20_/, '').replace(/_joint$/, '').replaceAll('_', ' ');
  const value = document.createElement('output');
  value.className = 'joint-value';
  line.append(title, value);
  const slider = document.createElement('input');
  slider.type = 'range';
  slider.min = toDisplay(info.lower);
  slider.max = toDisplay(info.upper);
  slider.step = 'any';
  slider.setAttribute('aria-label', name);
  slider.addEventListener('input', () => {
    const position = linear ? Number(slider.value) : Number(slider.value) * Math.PI / 180;
    if (!isRvizMode) setJoint(name, position);
    setTarget(name, position);
    pending[name] = position;
    apiStatus.classList.remove('error');
    sendPending();
  });
  const range = document.createElement('div');
  range.className = 'range-ends';
  const left = document.createElement('span');
  const right = document.createElement('span');
  left.textContent = linear ? `${info.lower.toFixed(2)} m` : `${toDisplay(info.lower).toFixed(0)}°`;
  right.textContent = linear ? `${info.upper.toFixed(2)} m` : `${toDisplay(info.upper).toFixed(0)}°`;
  range.append(left, right);
  const target = document.createElement('div');
  target.className = 'target-readout';
  target.hidden = !isRvizMode;
  row.append(line, slider, range, target);
  sliderViews.set(name, { slider, value, target });
  return row;
}

function buildControls() {
  for (const [heading, predicate] of [
    ['Portal axes', name => name === 'rail_center_joint' || name === 'ur20_mount_joint'],
    ['UR20 joints', name => name !== 'rail_center_joint' && name !== 'ur20_mount_joint']
  ]) {
    const section = document.createElement('section');
    section.className = 'joint-section';
    const title = document.createElement('h3');
    title.textContent = heading;
    section.appendChild(title);
    for (const [name, info] of Object.entries(jointInfo)) {
      if (predicate(name)) section.appendChild(jointRow(name, info));
    }
    controlPanel.appendChild(section);
  }
  Object.entries(jointPositions).forEach(([name, value]) => setJoint(name, value));
}

document.getElementById('reset-joints').addEventListener('click', () => {
  Object.entries(homePositions).forEach(([name, value]) => {
    if (!isRvizMode) setJoint(name, value);
    setTarget(name, value);
    pending[name] = value;
  });
  sendPending();
});
document.getElementById('roof-toggle').addEventListener('change', event => {
  const roof = linkGroups.get('roof');
  if (roof) roof.visible = event.target.checked;
});
document.getElementById('grid-toggle').addEventListener('change', event => {
  grid.visible = event.target.checked;
});
document.getElementById('view-home').addEventListener('click', () => {
  camera.position.set(13, -17, 11);
  controls.target.set(0, 0, 1.6);
  controls.update();
});
document.getElementById('view-robot').addEventListener('click', () => {
  const robot = linkGroups.get('ur20_base_link_inertia');
  if (!robot) return;
  robot.updateWorldMatrix(true, false);
  const target = robot.getWorldPosition(new THREE.Vector3());
  controls.target.copy(target);
  camera.position.copy(target).add(new THREE.Vector3(2.6, -3.4, 2.2));
  controls.update();
});

const resize = () => {
  const width = Math.max(1, viewport.clientWidth);
  const height = Math.max(1, viewport.clientHeight);
  renderer.setSize(width, height);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
};
new ResizeObserver(resize).observe(viewport);
function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}
animate();

fetch('/api/model').then(response => {
  if (!response.ok) throw new Error(`Model request failed: ${response.status}`);
  return response.json();
}).then(async model => {
  jointInfo = model.joints;
  jointPositions = model.positions;
  homePositions = { ...model.home };
  isRvizMode = model.mode === 'rviz';
  if (isRvizMode) {
    document.getElementById('control-intro').textContent =
      'Sliders set requested positions. The numbers and 3D model follow the pose accepted by the collision guard in RViz.';
    document.getElementById('limit-notice').textContent =
      'RViz model collision checks are active. This remains a sampled preview and does not control hardware.';
    document.getElementById('mode-label').textContent = 'Waiting for RViz · simulation only';
  }
  buildControls();
  Object.entries(model.targets).forEach(([name, value]) => setTarget(name, value));
  if (isRvizMode) {
    syncState();
    setInterval(syncState, 120);
  }
  await buildRobot(model.urdf);
  Object.entries(jointPositions).forEach(([name, value]) => setJoint(name, value, !isRvizMode));
}).catch(error => {
  viewerStatus.textContent = error.message;
  console.error(error);
});
