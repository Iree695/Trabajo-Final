import { PianoAudio } from "./audio.js?v=11";
import { countInDuration, meterAt, pulsesPerMeasure, scoreBeats, scoreDuration } from "./metronome.js?v=13";

const $ = id => document.getElementById(id);
const audio = new PianoAudio();
const pending = new Map();
const references = new Map();
const noteNames = ["Do", "Do♯", "Re", "Re♯", "Mi", "Fa", "Fa♯", "Sol", "Sol♯", "La", "La♯", "Si"];
const computerKeys = new Map([...("awsedftgyhujk")].map((key, semitone) => [key, semitone]));
const virtualHeld = new Map();
const pressed = new Map();
const listening = new Map();
const pedals = new Set();
const keyboardElements = new Map();

let requestID = 0;
let engine;
let localAPI;
let midiAccess;
let midiPort;
let midiPortMonitor;
let unavailableMIDIPort;
let wantsMIDI = false;
let view = "gemelo";
let source = "none";
let computerBaseNote = 60;
let take;
let capture;
let playback;
let metronome;
let processing = false;
let history = loadHistory();

function newHistoryID() {
    return crypto.randomUUID();
}

function loadHistory() {
    try {
        const stored = localStorage.getItem("practicemate-session");
        if (stored && /^[a-z0-9-]{1,60}$/.test(stored)) return stored;
        const created = newHistoryID();
        localStorage.setItem("practicemate-session", created);
        return created;
    } catch {
        return newHistoryID();
    }
}

function getWorker() {
    if (engine) return engine;
    engine = new Worker("./engine.worker.js?v=16");
    engine.onmessage = ({ data: { id, result, error } }) => {
        const request = pending.get(id);
        if (!request) return;
        pending.delete(id);
        if (error) request.reject(new Error(error));
        else request.resolve(result);
    };
    engine.onerror = () => {
        for (const request of pending.values()) request.reject(new Error("No se pudo iniciar el análisis MIDI."));
        pending.clear();
        engine.terminate();
        engine = undefined;
    };
    return engine;
}

function detectLocalAPI() {
    if (!["localhost", "127.0.0.1"].includes(location.hostname)) return false;
    localAPI ??= fetch("./api/health", { signal: AbortSignal.timeout(2000) })
        .then(response => response.ok ? response.json() : null)
        .then(status => status?.engine === "python-local")
        .catch(() => false);
    return localAPI;
}

async function localMIDIInputs() {
    if (!await detectLocalAPI()) return null;
    try {
        const response = await fetch("./api/midi-inputs", { signal: AbortSignal.timeout(2000) });
        if (!response.ok) return null;
        const { inputs } = await response.json();
        return Array.isArray(inputs) ? inputs : null;
    } catch {
        return null;
    }
}

function includesMIDIInput(inputs, port) {
    const name = port.name?.trim().toLowerCase();
    return Boolean(name && inputs.some(input => {
        const listed = input.trim().toLowerCase();
        return listed === name || listed.replace(/\s+\d+$/, "") === name;
    }));
}

function encodeBytes(buffer) {
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 32768) {
        binary += String.fromCharCode(...bytes.subarray(offset, offset + 32768));
    }
    return btoa(binary);
}

async function analyzeLocally(action, settings, files) {
    const payload = { action, settings };
    for (const [field, bytes] of Object.entries(files)) payload[field] = encodeBytes(bytes);
    const response = await fetch("./api/midi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(45000),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "La API local no pudo analizar el MIDI.");
    if (result.midi) result.midi = Uint8Array.from(atob(result.midi), char => char.charCodeAt(0));
    return result;
}

async function analyze(action, settings = {}, files = {}) {
    if (await detectLocalAPI()) return analyzeLocally(action, settings, files);
    const worker = getWorker();
    return new Promise((resolve, reject) => {
        const id = ++requestID;
        const timeout = setTimeout(() => {
            pending.delete(id);
            reject(new Error("El análisis está tardando demasiado. Recarga la página y vuelve a intentar."));
        }, 45000);
        pending.set(id, {
            resolve: result => { clearTimeout(timeout); resolve(result); },
            reject: error => { clearTimeout(timeout); reject(error); },
        });
        worker.postMessage({ id, action, settings, ...files });
    });
}

function showNotice(message = "", informational = false) {
    $("notice").textContent = message;
    $("notice").hidden = !message;
    $("notice").classList.toggle("info", informational);
    $("notice").setAttribute("role", informational ? "status" : "alert");
}

function reportStatus(message) {
    $("take-status").textContent = message;
}

function noteName(pitch) {
    return `${noteNames[pitch % 12]}${Math.floor(pitch / 12) - 1}`;
}

function buildKeyboard(container, first, last) {
    const notes = new Map();
    const white = [];
    const black = new Set([1, 3, 6, 8, 10]);
    container.replaceChildren();
    for (let note = first; note <= last; note += 1) {
        if (!black.has(note % 12)) white.push(note);
    }
    for (let index = 0; index < white.length; index += 1) {
        const note = white[index];
        const key = document.createElement("button");
        key.type = "button";
        key.className = "key white";
        key.tabIndex = -1;
        key.setAttribute("aria-label", noteName(note));
        if (note % 12 === 0) {
            const label = document.createElement("span");
            label.textContent = Math.floor(note / 12) - 1;
            key.append(label);
        }
        wireKey(key, note);
        container.append(key);
        notes.set(note, key);
        if (white[index + 1] - note === 2) {
            const sharp = document.createElement("button");
            sharp.type = "button";
            sharp.className = "key black";
            sharp.tabIndex = -1;
            sharp.setAttribute("aria-label", noteName(note + 1));
            const width = 60 / white.length;
            sharp.style.width = `${width}%`;
            sharp.style.left = `${100 * (index + 1) / white.length - width / 2}%`;
            wireKey(sharp, note + 1);
            container.append(sharp);
            notes.set(note + 1, sharp);
        }
    }
    keyboardElements.set(container, notes);
    paintKeys();
}

function wireKey(key, note) {
    key.addEventListener("pointerdown", event => {
        if (source !== "virtual") return;
        event.preventDefault();
        focusVirtualKeyboard();
        key.setPointerCapture(event.pointerId);
        virtualNoteDown(`pointer-${event.pointerId}`, note);
    });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
        key.addEventListener(type, event => virtualNoteUp(`pointer-${event.pointerId}`));
    }
}

function focusVirtualKeyboard() {
    if (source !== "virtual") return;
    if (view === "gemelo") $("twin-keys").focus({ preventScroll: true });
    else if (!$("recording").hidden) $("practice-keys").focus({ preventScroll: true });
}

function setComputerOctave(baseNote) {
    const keyboard = $(view === "gemelo" ? "twin-keys" : "practice-keys");
    const pitches = [...keyboardElements.get(keyboard).keys()];
    const lowestC = Math.ceil(Math.min(...pitches) / 12) * 12;
    const highestStart = Math.floor(Math.max(...pitches) / 12) * 12 - 12;
    computerBaseNote = Math.max(lowestC, Math.min(highestStart, baseNote));
    const range = `Octava activa · ${noteName(computerBaseNote)} a ${noteName(computerBaseNote + 12)}`;
    for (const id of ["twin-octave", "practice-octave"]) {
        const label = $(id);
        if (label.textContent !== range) label.textContent = range;
    }
}

function paintKeys() {
    const active = playback && playback.mode !== "demo" ? listening : pressed;
    const pitches = new Set([...active.values()].map(data => data[1]));
    for (const keyboard of keyboardElements.values()) {
        for (const [note, element] of keyboard) element.classList.toggle("active", pitches.has(note));
    }
}

function setLastNote(note) {
    for (const label of document.querySelectorAll(".last-note")) {
        label.textContent = `Última nota · ${noteName(note)}`;
    }
}

function updatePressed(target, data) {
    const [status, pitch, velocity] = data;
    const type = status & 0xf0;
    const channel = status & 15;
    const key = channel * 128 + pitch;
    if (type === 0x90 && velocity > 0) {
        target.set(key, data);
        setLastNote(pitch);
    } else if (type === 0x80 || type === 0x90) {
        target.delete(key);
    } else if (type === 0xb0 && (pitch === 120 || pitch === 123)) {
        for (const [held, message] of target) {
            if ((message[0] & 15) === channel) target.delete(held);
        }
    }
    paintKeys();
}

function showTwinNote(data, timestamp) {
    const [status, pitch, velocity] = data;
    const type = status & 0xf0;
    if (type !== 0x80 && type !== 0x90) return;
    const down = type === 0x90 && velocity > 0;
    const name = noteName(pitch);
    $("twin-event").textContent = `${down ? "Pulsada" : "Liberada"} · ${name} (MIDI ${pitch})`;
    if (down) $("twin-velocity").textContent = `${velocity} de 127 · ${name}`;
    $("twin-event-time").textContent = capture?.mode === "gemelo" && timestamp >= capture.start ?
        `${Math.round(timestamp - capture.start)} ms` : "—";
}

function showTwinTake(events, duration, origin, interrupted = false) {
    const count = events.filter(([, data]) => (data[0] & 0xf0) === 0x90 && data[2] > 0).length;
    const seconds = (duration / 1000).toLocaleString("es-ES", { maximumFractionDigits: 2 });
    const state = interrupted ? "Interrumpida" : count ? "Lista" : "Sin notas";
    const summary = $("twin-summary");
    summary.dataset.quality = interrupted ? "interrupted" : "closed";
    summary.textContent = `${state} · ${origin} · ${seconds} s · ${count} ${count === 1 ? "pulsación" : "pulsaciones"}`;
    if (!count && take) summary.textContent += ". La toma anterior sigue disponible.";
}

function receive(message, timestamp = performance.now(), audible = false) {
    const data = [...message];
    if (data[0] < 0x80 || data[0] >= 0xf0) return;
    if (capture && (!capture.exercise || timestamp >= capture.start)) {
        capture.events.push([Math.max(0, timestamp - capture.start), data]);
    }
    if ((data[0] & 0xf0) === 0xb0 && data[1] === 64) {
        const channel = data[0] & 15;
        if (data[2] >= 64) pedals.add(channel);
        else pedals.delete(channel);
    }
    updatePressed(pressed, data);
    if (view === "gemelo") showTwinNote(data, timestamp);
    if (audible) audio.play(data);
}

function virtualNoteDown(identifier, note) {
    if (virtualHeld.has(identifier)) return;
    const alreadyHeld = [...virtualHeld.values()].includes(note);
    virtualHeld.set(identifier, note);
    if (alreadyHeld) return;
    audio.activate().catch(() => showNotice("No se pudo iniciar el audio del navegador."));
    if (playback && playback.mode !== "demo") stopPlayback();
    receive([0x90, note, 82], performance.now(), true);
}

function virtualNoteUp(identifier) {
    const note = virtualHeld.get(identifier);
    if (note === undefined) return;
    virtualHeld.delete(identifier);
    if (![...virtualHeld.values()].includes(note)) receive([0x80, note, 0], performance.now(), true);
}

window.addEventListener("keydown", event => {
    if (source !== "virtual" || event.repeat || event.ctrlKey || event.altKey || event.metaKey ||
        event.target.closest("input, select, textarea")) return;
    const key = event.key.toLowerCase();
    if (key === "z" || key === "x") {
        event.preventDefault();
        setComputerOctave(computerBaseNote + (key === "z" ? -12 : 12));
    } else if (computerKeys.has(key)) {
        event.preventDefault();
        virtualNoteDown(`key-${key}`, computerBaseNote + computerKeys.get(key));
    }
});
window.addEventListener("keyup", event => virtualNoteUp(`key-${event.key.toLowerCase()}`));
window.addEventListener("blur", () => {
    for (const key of virtualHeld.keys()) virtualNoteUp(key);
});

function updateControls() {
    const capturing = Boolean(capture);
    const playing = playback && playback.mode !== "demo";
    const connected = source === "midi";
    $("source-status").textContent = connected ? "MIDI conectado" :
        source === "virtual" ? "Teclado virtual" : source === "demo" ? "Demo activa" : "Sin conexión MIDI";
    $("device-description").textContent = connected ? midiPort.name : source === "virtual" ?
        "Toca en pantalla o con el teclado del ordenador." :
        "Conecta tu teclado por USB o utiliza el teclado virtual.";
    $("connect-button").textContent = connected ? "Desconectar piano" : "Conectar piano";
    $("connect-button").disabled = processing || (capturing && !connected);
    $("virtual-button").disabled = capturing || processing;
    $("port-select").disabled = capturing || processing;
    for (const hint of document.querySelectorAll(".virtual-hint")) hint.hidden = source !== "virtual";
    for (const keyboard of keyboardElements.keys()) keyboard.tabIndex = source === "virtual" ? 0 : -1;
    $("record-button").textContent = capturing ? "Detener grabación" : "Grabar";
    $("record-button").disabled = processing || (capturing && capture.mode !== "gemelo") ||
        (!capturing && source === "none");
    $("play-button").textContent = playing ? "Detener reproducción" : "Reproducir toma";
    $("play-button").disabled = capturing || (!take && !playing);
    $("download-button").disabled = !take || capturing || processing;
    $("import-button").disabled = capturing || processing;
    $("demo-button").textContent = playback?.mode === "demo" ? "Detener demo" : "Iniciar demo";
    $("demo-button").disabled = capturing || processing;
    $("preview-button").disabled = capturing || processing || !$("exercise").value;
    $("preview-button").textContent = playback?.mode === "reference" ? "Detener escucha" : "Escuchar fragmento";
    $("start-button").disabled = capturing || processing || !$("exercise").value;
    $("listen-result").textContent = playing && playback.mode === "take" ? "Detener escucha" : "Escuchar toma";
}

function closeMIDIPort() {
    if (!midiPort) return;
    const port = midiPort;
    midiPort = null;
    clearInterval(midiPortMonitor);
    midiPortMonitor = null;
    port.onmidimessage = null;
    port.onstatechange = null;
    port.close().catch(() => {});
}

function setSource(next) {
    if (source !== next && !playback) audio.silence();
    if (next !== "midi") closeMIDIPort();
    source = next;
    pressed.clear();
    pedals.clear();
    virtualHeld.clear();
    $("twin-event").textContent = "Sin eventos";
    $("twin-velocity").textContent = "—";
    $("twin-event-time").textContent = "—";
    paintKeys();
    updateControls();
}

function disconnectMIDI(message = "") {
    wantsMIDI = false;
    if (capture?.source === "midi") closeCapture(true);
    $("port-field").hidden = true;
    setSource("none");
    showNotice(message);
}

function refreshMIDIPorts(event) {
    if (!midiAccess || !wantsMIDI) return;
    const changedPort = event?.port;
    const disconnectedID = changedPort?.type === "input" && changedPort.state === "disconnected" ?
        changedPort.id : null;
    const inputs = [...midiAccess.inputs.values()].filter(input =>
        input.state === "connected" && input.id !== disconnectedID);
    const selector = $("port-select");
    selector.replaceChildren(...inputs.map(input => new Option(input.name || "Dispositivo MIDI", input.id)));
    $("port-field").hidden = inputs.length === 0;
    if (midiPort?.state === "connected" && inputs.some(input => input.id === midiPort.id)) {
        selector.value = midiPort.id;
        return;
    }
    if (midiPort && capture?.source === "midi") closeCapture(true);
    if (midiPort) setSource("none");
    if (inputs.length) {
        connectPort(inputs[0].id);
    } else {
        showNotice("El piano MIDI está desconectado. Comprueba el cable y vuelve a conectar.");
    }
}

function connectPort(id) {
    const input = midiAccess?.inputs.get(id);
    if (!input || input.state !== "connected" || midiPort === input) return;
    closeMIDIPort();
    stopPlayback();
    midiPort = input;
    setSource("midi");
    midiPort.onmidimessage = event => receive(event.data, event.timeStamp);
    midiPort.onstatechange = refreshMIDIPorts;
    monitorMIDIPort(input);
    $("port-select").value = id;
    showNotice();
}

function monitorMIDIPort(input) {
    let checking = false;
    let observedLocally = false;
    let misses = 0;
    async function check() {
        if (input.state !== "connected" || midiAccess.inputs.get(input.id)?.state !== "connected") {
            refreshMIDIPorts();
            return;
        }
        if (checking) return;
        checking = true;
        const available = await localMIDIInputs();
        checking = false;
        if (midiPortMonitor !== timer) return;
        const seen = available && includesMIDIInput(available, input);
        observedLocally ||= Boolean(seen);
        // A failed query or a single missing snapshot is not a disconnect.
        misses = available && !seen ? misses + 1 : 0;
        if (observedLocally && misses >= 2) {
            unavailableMIDIPort = input.id;
            disconnectMIDI("El piano MIDI se desconectó. Reconéctalo y pulsa Conectar piano.");
        }
    }
    const timer = setInterval(check, 1000);
    midiPortMonitor = timer;
    check();
}

async function connectMIDI() {
    if (source === "midi") {
        disconnectMIDI(capture ? "Grabación interrumpida al desconectar el piano." : "");
        return;
    }
    if (typeof navigator.requestMIDIAccess !== "function") {
        showNotice("Este navegador no ofrece acceso MIDI. Puedes usar el teclado virtual o abrir la web en Chrome.");
        return;
    }
    try {
        midiAccess = await navigator.requestMIDIAccess();
        const missing = midiAccess.inputs.get(unavailableMIDIPort);
        if (missing?.state === "connected") {
            const available = await localMIDIInputs();
            if (available && !includesMIDIInput(available, missing)) {
                showNotice("El piano sigue desconectado. Comprueba el cable y vuelve a pulsar Conectar piano.");
                return;
            }
        }
        unavailableMIDIPort = undefined;
        wantsMIDI = true;
        midiAccess.onstatechange = refreshMIDIPorts;
        refreshMIDIPorts();
    } catch {
        wantsMIDI = false;
        showNotice("El navegador no permitió acceder al piano. Habilita el permiso MIDI y vuelve a pulsar Conectar piano.");
    }
}

function showView() {
    view = location.hash === "#practica" ? "practica" : "gemelo";
    setComputerOctave(computerBaseNote);
    document.body.dataset.view = view;
    $("gemelo").hidden = view !== "gemelo";
    $("practica").hidden = view !== "practica";
    $("nav-gemelo").toggleAttribute("aria-current", view === "gemelo");
    $("nav-practice").toggleAttribute("aria-current", view === "practica");
    $(view === "gemelo" ? "nav-gemelo" : "nav-practice").setAttribute("aria-current", "page");
}

function showPractice(stage) {
    for (const panel of ["prepare", "recording", "results"]) $(panel).hidden = stage !== panel;
    updateControls();
}

function stopPlayback() {
    if (!playback) return;
    const wasDemo = playback.mode === "demo";
    if (playback.mode === "reference" && metronome?.preview) stopMetronome();
    clearTimeout(playback.timer);
    playback = null;
    audio.silence();
    listening.clear();
    if (wasDemo) {
        for (const data of [...pressed.values()]) receive([0x80 | (data[0] & 15), data[1], 0]);
        if (source === "demo") setSource("none");
    }
    paintKeys();
    updateControls();
}

function playSequence(sequence, mode, clickExercise = null) {
    stopPlayback();
    const lead = clickExercise ? 0.02 : 0;
    const player = { mode, start: performance.now() + lead * 1000, index: 0, timer: null };
    playback = player;
    if (clickExercise) startScoreMetronome(clickExercise, audio.context.currentTime + lead, { preview: true });
    function advance() {
        if (playback !== player) return;
        const elapsed = performance.now() - player.start;
        while (player.index < sequence.events.length && sequence.events[player.index][0] <= elapsed + 1) {
            const [instant, data] = sequence.events[player.index++];
            if (mode === "demo") receive(data, player.start + instant, true);
            else {
                audio.play(data);
                updatePressed(listening, data);
            }
        }
        if (player.index === sequence.events.length && elapsed >= sequence.duration - 1) {
            if (mode === "demo") {
                player.start = performance.now();
                player.index = 0;
                player.timer = setTimeout(advance, 0);
            } else {
                stopPlayback();
            }
            return;
        }
        const next = sequence.events[player.index]?.[0] ?? sequence.duration;
        player.timer = setTimeout(advance, Math.max(1, next - elapsed - 1));
    }
    updateControls();
    advance();
}

async function togglePlayback() {
    if (playback && playback.mode !== "demo") {
        stopPlayback();
    } else if (take) {
        await audio.activate();
        playSequence(take, "take");
    }
}

function stopMetronome() {
    if (metronome) {
        clearInterval(metronome.timer);
        for (const timer of metronome.visuals) clearTimeout(timer);
        metronome.output.disconnect();
    }
    metronome = null;
    $("metronome-position").textContent = "";
    $("preview-pulse").textContent = "";
    updateMetronomeText();
}

function updateMetronomeText() {
    const exercise = capture?.exercise;
    const meter = exercise && (metronome?.playingMeter ?? meterAt(exerciseMeters(exercise), exercise.first));
    let status = "";
    if (exercise) {
        const kind = capture.preparing ? "Compás de entrada" : "Metrónomo";
        status = `${kind} · ${meter.numerator}/${meter.denominator} · ${exercise.tempo} BPM`;
        if (!capture.preparing) status += metronome ? " · activado" : " · desactivado";
    }
    if ($("metronome-status").textContent !== status) $("metronome-status").textContent = status;
    $("metronome-button").textContent = metronome ? "Desactivar metrónomo" : "Activar metrónomo";
    $("metronome-button").disabled = Boolean(capture?.preparing);
}

function exerciseMeters(exercise) {
    return references.get(exercise.reference)?.meters;
}

function startScoreMetronome(exercise, origin, { preview = false, intro = false, continuePlaying = true } = {}) {
    stopMetronome();
    const last = preview ? exercise.last : continuePlaying ? Infinity : exercise.first - 1;
    const beats = scoreBeats(exerciseMeters(exercise), exercise.first, exercise.tempo, last, intro);
    const output = audio.context.createGain();
    output.connect(audio.output);
    const clock = { next: beats.next(), timer: null, preview, output, visuals: new Set() };
    const tick = () => {
        const now = audio.context.currentTime;
        while (!clock.next.done && origin + clock.next.value.seconds < now + 0.08) {
            const beat = clock.next.value;
            const at = origin + beat.seconds;
            clock.next = beats.next();
            if (at < now) continue;
            audio.click(at, beat.pulse === 1, output);
            const timer = setTimeout(() => {
                clock.visuals.delete(timer);
                clock.playingMeter = beat.meter;
                const label = preview ? "preview-pulse" : "metronome-position";
                $(label).textContent = beat.countIn ? `Entrada · Pulso ${beat.pulse} de ${beat.count}` :
                    `Compás ${beat.measure} · Pulso ${beat.pulse} de ${beat.count}`;
                if (!preview) updateMetronomeText();
            }, (at - now) * 1000);
            clock.visuals.add(timer);
        }
    };
    metronome = clock;
    tick();
    clock.timer = setInterval(tick, 24);
    updateMetronomeText();
}

function startMetronome() {
    if (!capture?.exercise || capture.preparing || !audio.context) return;
    capture.exercise.metronome = true;
    startScoreMetronome(capture.exercise, capture.audioStart);
}

function beginPracticeCapture(session) {
    if (capture !== session) return;
    const remaining = session.audioStart - audio.context.currentTime;
    if (remaining > 0) {
        session.countTimer = setTimeout(() => beginPracticeCapture(session), Math.ceil(remaining * 1000));
        return;
    }
    session.preparing = false;
    session.events.unshift(...[...pedals].map(channel => [0, [0xb0 | channel, 64, 127]]));
    $("recording-heading").textContent = "Grabando ejercicio";
    $("finish-recording").textContent = "Terminar de grabar";
    if (!session.exercise.metronome) stopMetronome();
    else updateMetronomeText();
    reportStatus("Grabando la interpretación…");
}

function startCapture(mode, exercise = null) {
    if (capture || processing) return;
    if (mode === "practica" && playback?.mode === "demo") stopPlayback();
    if (source === "none") {
        showNotice("El piano está desconectado. Conecta el Yamaha o activa el teclado virtual.");
        return;
    }
    if (playback && playback.mode !== "demo") stopPlayback();
    const events = [];
    if (!exercise) {
        for (const data of pressed.values()) events.push([0, data]);
        for (const channel of pedals) events.push([0, [0xb0 | channel, 64, 127]]);
    }
    const meter = exercise && meterAt(exerciseMeters(exercise), exercise.first);
    const preparation = exercise ? 0.05 + countInDuration(meter, exercise.tempo) : 0;
    const session = { mode, exercise, source, start: performance.now() + preparation * 1000, events,
        audioStart: exercise ? audio.context.currentTime + preparation : null, preparing: Boolean(exercise) };
    if (mode === "gemelo") {
        session.origin = { midi: midiPort?.name || "Entrada MIDI", virtual: "Teclado virtual", demo: "Demo" }[source];
        $("twin-event-time").textContent = "—";
    }
    capture = session;
    showNotice();
    if (exercise) {
        exercise.metronome = $("prepare-click").checked;
        $("recording-heading").textContent = "Prepárate";
        $("finish-recording").textContent = "Cancelar entrada";
        $("recording-context").textContent = exerciseCaption(exercise);
        showPractice("recording");
        startScoreMetronome(exercise, session.audioStart, { intro: true, continuePlaying: exercise.metronome });
        session.countTimer = setTimeout(() => beginPracticeCapture(session), preparation * 1000);
    }
    updateMetronomeText();
    reportStatus(exercise ? "Escucha el compás de entrada." : "Grabando la interpretación…");
    updateControls();
    focusVirtualKeyboard();
}

async function closeCapture(interrupted = false) {
    if (!capture) return;
    const finished = capture;
    capture = null;
    clearTimeout(finished.countTimer);
    stopMetronome();
    if (finished.preparing) {
        showPractice("prepare");
        reportStatus(interrupted ? "Se desconectó el piano durante la entrada." : "Entrada cancelada.");
        return;
    }
    const elapsed = performance.now() - finished.start;
    if (playback?.mode === "demo") stopPlayback();
    const events = finished.events.sort((left, right) => left[0] - right[0]);
    const duration = Math.max(elapsed, events.at(-1)?.[0] ?? 0);
    for (const note of pressed.values()) events.push([duration, [0x80 | (note[0] & 15), note[1], 0]]);
    for (const channel of pedals) events.push([duration, [0xb0 | channel, 64, 0]]);
    const hasNotes = events.some(([, data]) => (data[0] & 0xf0) === 0x90 && data[2] > 0);
    if (hasNotes) {
        take = { events, duration, midi: null };
        if (!interrupted) playSequence(take, "take");
    }
    reportStatus(interrupted ? "Grabación interrumpida." : hasNotes ?
        "Grabación lista. Puedes escucharla o guardarla." : "No se registraron notas.");
    if (!finished.exercise) {
        showTwinTake(events, duration, finished.origin, interrupted);
        updateControls();
        return;
    }
    processing = true;
    showPractice("results");
    $("result-context").textContent = exerciseCaption(finished.exercise);
    $("result-actions").hidden = true;
    $("result-content").replaceChildren(element("p", "Analizando la toma…", "card"));
    try {
        const reference = await referenceBytes(finished.exercise.reference);
        const data = await analyze("capture", {
            events, duration, exercise: finished.exercise, source: finished.source, interrupted, history,
            startOffsetSeconds: 0,
        }, { reference });
        if (hasNotes && data.midi && take?.events === events) take.midi = data.midi;
        const evaluatedEnd = data.feedback?.evaluated_last_measure;
        if (evaluatedEnd) {
            const evaluated = { ...finished.exercise, last: evaluatedEnd };
            $("result-context").textContent = exerciseCaption(evaluated);
            if ($("exercise").value === evaluated.reference) $("last").value = evaluatedEnd;
        }
        renderFeedback(data.feedback);
    } catch (error) {
        renderFeedback({ notice: `No se pudo analizar la toma. ${error.message}` });
    } finally {
        processing = false;
        updateControls();
    }
}

async function referenceBytes(id) {
    const reference = references.get(id);
    if (!reference) throw new Error("Selecciona un ejercicio.");
    if (!reference.bytes) {
        const response = await fetch(reference.url);
        if (!response.ok) throw new Error("No se pudo abrir la referencia MIDI.");
        reference.bytes = await response.arrayBuffer();
    }
    return reference.bytes;
}

async function loadCatalog() {
    try {
        const response = await fetch("./ejercicios.json?v=11");
        if (!response.ok) throw new Error();
        const items = await response.json();
        for (const item of items) references.set(item.id, item);
        const selected = $("exercise").value;
        $("exercise").replaceChildren(new Option("Selecciona un ejercicio", ""),
            ...[...references.values()].map(item => new Option(item.name, item.id)));
        $("exercise").value = selected;
        $("exercise").disabled = false;
    } catch {
        $("exercise").replaceChildren(new Option("Selecciona una referencia MIDI", ""));
        $("exercise").disabled = false;
        showNotice("No se pudo cargar la biblioteca de ejercicios.");
    }
    updateControls();
}

function applyReference() {
    if (playback?.mode === "reference") stopPlayback();
    const reference = references.get($("exercise").value);
    if (reference) {
        for (const control of [$("first"), $("last")]) {
            control.min = reference.first;
            control.max = reference.last;
        }
        $("first").value = reference.first;
        $("last").value = Math.min(reference.last, reference.first + 1);
        $("tempo").value = Number(reference.bpm.toFixed(1));
    }
    showNotice();
    updateMeterPreview();
    updateControls();
}

function updateMeterPreview() {
    const item = references.get($("exercise").value);
    if (!item) {
        $("prepare-meter").textContent = "";
        return;
    }
    const meter = meterAt(item.meters, $("first").valueAsNumber || item.first);
    $("prepare-meter").textContent = `Inicio en ${meter.numerator}/${meter.denominator} · ` +
        `${pulsesPerMeasure(meter)} pulsos por compás.`;
}

function exerciseSettings() {
    const reference = $("exercise").value;
    const item = references.get(reference);
    if (!item) throw new Error("Selecciona un ejercicio.");
    const first = $("first").valueAsNumber;
    const last = $("last").valueAsNumber;
    const tempo = $("tempo").valueAsNumber;
    if (!Number.isInteger(first) || !Number.isInteger(last) ||
        first < item.first || last > item.last || first > last) {
        throw new Error(`Selecciona un fragmento entre los compases ${item.first} y ${item.last}.`);
    }
    if (item.measures && !item.measures.some(measure => first <= measure && measure <= last)) {
        throw new Error("Selecciona un fragmento que contenga notas.");
    }
    if (!Number.isFinite(tempo) || tempo < 1 || tempo > 600) throw new Error("El tempo debe estar entre 1 y 600 BPM.");
    return { reference, first, last, tempo, metronome: false };
}

function exerciseCaption(item) {
    return `${references.get(item.reference)?.name} · Compases ${item.first}–${item.last} · ${item.tempo} BPM`;
}

async function startPractice() {
    try {
        const exercise = exerciseSettings();
        await audio.activate();
        startCapture("practica", exercise);
    } catch (error) {
        showNotice(error.message);
    }
}

function element(tag, text = "", className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    return node;
}

function listSection(title, entries, className = "card") {
    const section = element("section", "", className);
    section.append(element("h2", title));
    const list = element("ul");
    for (const text of entries) list.append(element("li", text));
    section.append(list);
    return section;
}

function renderCorrections(feedback) {
    const section = element("section", "", "card corrections");
    section.append(element("h2", feedback.previous ? "Qué cambió" : "Qué corregir"));
    if (!feedback.corrections) {
        section.append(element("p", "Reinicia PracticeMate para ver las correcciones por compás."));
    } else if (!feedback.corrections.length) {
        section.append(element("p", "Esta parte te salió bien."));
    } else {
        let lastMeasure;
        for (const { measure, beat, instructions } of feedback.corrections) {
            if (measure !== lastMeasure) {
                section.append(element("h3", `Compás ${measure}`));
                lastMeasure = measure;
            }
            if (beat !== null) section.append(element("h4", `Pulso ${beat}`));
            const list = element("ul");
            for (const text of instructions) list.append(element("li", text));
            section.append(list);
        }
    }
    return section;
}

function renderFeedback(feedback) {
    const parent = $("result-content");
    const hasResult = Boolean(feedback?.current);
    $("repeat-click").hidden = !hasResult;
    $("repeat").hidden = !hasResult;
    $("retry").hidden = hasResult;
    $("listen-result").hidden = !take;
    $("result-actions").hidden = false;
    if (!hasResult) {
        parent.replaceChildren(element("p", feedback?.notice || "La toma no se pudo analizar.", "result-error"));
        if (feedback?.details?.length) {
            const details = listSection("Qué revisar", feedback.details);
            const end = feedback.suggested_last_measure;
            if (end) {
                const button = element("button", `Usar compases ${$("first").value}–${end}`, "quiet");
                button.type = "button";
                button.addEventListener("click", () => {
                    backToPreparation();
                    $("last").value = end;
                    $("start-button").focus();
                });
                const actions = element("div", "", "actions section-actions");
                actions.append(button);
                details.append(actions);
            }
            parent.append(details);
        }
        return;
    }
    const { current, previous, recommendation } = feedback;
    const result = current.analysis;
    const grid = element("div", "", "result-grid");
    const comparison = element("section", "", "card wide");
    comparison.append(element("h2", previous ? "Comparación de intentos" : "Primer intento"));
    if (feedback.details?.length) comparison.append(element("p", feedback.details.join(" ")));
    const table = element("table");
    const header = table.createTHead().insertRow();
    for (const heading of previous ? ["Indicador", "Anterior", "Actual"] : ["Indicador", "Actual"]) {
        const cell = element("th", heading);
        cell.scope = "col";
        header.append(cell);
    }
    const scores = current.counts;
    const old = previous?.counts;
    const body = table.createTBody();
    for (const [kind, label] of [["notes", "Errores de nota"], ["rhythm", "Errores de ritmo"]]) {
        const row = body.insertRow();
        row.insertCell().textContent = label;
        if (old) row.insertCell().textContent = old[kind];
        row.insertCell().textContent = scores[kind];
    }
    comparison.append(table);
    if (scores.notes) {
        comparison.append(element("p", `Notas equivocadas · ${scores.wrong}. ` +
            `Notas que faltaron · ${scores.missing}. Notas de más · ${scores.extra}.`));
    }
    if (result.partial_scope?.length) {
        comparison.append(element("p", `Parte reconocida. Coincidieron ${result.matched_notes} de las ` +
            `${result.recorded_notes} notas tocadas. Las incidencias corresponden a la parte evaluada.`));
    }
    grid.append(comparison);
    grid.append(renderCorrections(feedback));
    const tempos = result.tempos.map(({ measure, bpm, approximate }) => {
        const estimate = bpm === null ? "Sin datos suficientes" :
            `${approximate ? "≈ " : ""}${Math.round(bpm)} BPM`;
        return `Compás ${measure} · ${estimate}`;
    });
    grid.append(listSection("Tempo por compás", tempos.length ? tempos :
        ["Se necesitan notas en dos momentos distintos para estimar el tempo."]));
    const advice = element("section", "", "card wide recommendation");
    advice.append(element("h2", "Qué practicar"), element("p", recommendation ?
        recommendation.reason : "El intento está dentro de la tolerancia del ejercicio."));
    grid.append(advice);
    parent.replaceChildren(grid);
}

function backToPreparation(clearReference = false) {
    stopPlayback();
    if (clearReference) {
        $("exercise").value = "";
        applyReference();
    }
    showPractice("prepare");
    showNotice();
}

function bind(id, event, handler) {
    $(id).addEventListener(event, async (eventObject) => {
        try {
            await handler(eventObject);
        } catch (error) {
            showNotice(error.message || "No se pudo completar la acción.");
        }
    });
}

bind("connect-button", "click", connectMIDI);
bind("port-select", "change", event => connectPort(event.target.value));
bind("virtual-button", "click", async () => {
    await audio.activate();
    stopPlayback();
    wantsMIDI = false;
    $("port-field").hidden = true;
    setSource("virtual");
    focusVirtualKeyboard();
    showNotice();
});
bind("keyboard-range", "change", event => {
    const full = event.target.value === "88";
    buildKeyboard($("twin-keys"), full ? 21 : 36, full ? 108 : 96);
    setComputerOctave(computerBaseNote);
    focusVirtualKeyboard();
});
bind("demo-button", "click", async () => {
    if (playback?.mode === "demo") {
        stopPlayback();
        return;
    }
    await audio.activate();
    wantsMIDI = false;
    $("port-field").hidden = true;
    setSource("demo");
    const pitches = [60, 62, 64, 65, 67, 65, 62, 60];
    const events = pitches.flatMap((note, index) => [
        [index * 520, [0x90, note, 76]], [index * 520 + 360, [0x80, note, 0]],
    ]);
    playSequence({ events, duration: 4500 }, "demo");
    showNotice();
});
bind("record-button", "click", async () => {
    if (capture) {
        await closeCapture();
        return;
    }
    await audio.activate();
    startCapture("gemelo");
});
bind("play-button", "click", togglePlayback);
bind("listen-result", "click", togglePlayback);
bind("download-button", "click", async () => {
    const selected = take;
    if (!selected) return;
    if (!selected.midi) {
        const response = await analyze("capture", { events: selected.events, duration: selected.duration });
        selected.midi = response.midi;
    }
    const url = URL.createObjectURL(new Blob([selected.midi], { type: "audio/midi" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "interpretacion.mid";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});

function checkedFile(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (file && file.size > 2 * 1024 * 1024) throw new Error("Elige un archivo MIDI de hasta 2 MB.");
    return file;
}

bind("import-button", "click", () => {
    audio.activate().catch(() => {});
    $("import-file").click();
});
bind("import-file", "change", async event => {
    const file = checkedFile(event);
    if (!file) return;
    reportStatus("Abriendo archivo MIDI…");
    const importedMidi = await file.arrayBuffer();
    try {
        const imported = await analyze("import", {}, { importedMidi });
        take = { ...imported, midi: importedMidi };
        showNotice();
        reportStatus(`MIDI abierto · ${file.name}`);
        showTwinTake(take.events, take.duration, `Archivo MIDI · ${file.name}`);
        playSequence(take, "take");
    } catch (error) {
        reportStatus("No se pudo abrir el archivo MIDI.");
        throw error;
    }
});
bind("exercise", "change", applyReference);
bind("first", "input", updateMeterPreview);
bind("reference-button", "click", () => $("reference-file").click());
bind("reference-file", "change", async event => {
    const file = checkedFile(event);
    if (!file) return;
    try {
        const bytes = await file.arrayBuffer();
        const info = await analyze("reference", {}, { reference: bytes });
        const id = newHistoryID();
        const name = file.name.replace(/\.midi?$/i, "");
        references.set(id, { ...info, id, name, bytes });
        $("exercise").add(new Option(name, id));
        $("exercise").value = id;
        applyReference();
    } catch {
        showNotice("No se pudo abrir la referencia MIDI. Selecciona otro ejercicio.");
    }
});
bind("preview-button", "click", async () => {
    if (playback?.mode === "reference") {
        stopPlayback();
        return;
    }
    const exercise = exerciseSettings();
    await audio.activate();
    $("preview-button").disabled = true;
    try {
        const reference = await referenceBytes(exercise.reference);
        const fragment = await analyze("fragment", exercise, { reference });
        if ($("prepare").hidden || $("exercise").value !== exercise.reference) return;
        const withClicks = $("prepare-click").checked;
        if (withClicks) {
            const seconds = scoreDuration(exerciseMeters(exercise), exercise.first, exercise.last, exercise.tempo);
            fragment.duration = Math.max(fragment.duration, seconds * 1000);
        }
        playSequence(fragment, "reference", withClicks ? exercise : null);
        showNotice();
    } finally {
        updateControls();
    }
});
bind("start-button", "click", startPractice);
bind("finish-recording", "click", () => closeCapture());
bind("metronome-button", "click", async () => {
    await audio.activate();
    if (metronome) stopMetronome();
    else startMetronome();
});
for (const [id, enabled] of [["repeat-click", true], ["repeat", false]]) {
    bind(id, "click", async () => {
        $("prepare-click").checked = enabled;
        backToPreparation();
        await startPractice();
    });
}
bind("retry", "click", () => backToPreparation());
bind("change-exercise", "click", () => backToPreparation(true));
bind("finish", "click", () => {
    backToPreparation();
    location.hash = "gemelo";
});
bind("new-history", "click", () => {
    history = newHistoryID();
    try { localStorage.setItem("practicemate-session", history); } catch { /* sesión temporal */ }
    showNotice("Sesión nueva. La comparación empieza con tu primera toma.", true);
});

window.addEventListener("hashchange", showView);
buildKeyboard($("twin-keys"), 36, 96);
buildKeyboard($("practice-keys"), 36, 96);
showView();
showPractice("prepare");
loadCatalog();
