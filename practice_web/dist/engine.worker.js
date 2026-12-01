const RUNTIME = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";

function sync(runtime, load) {
    return new Promise((resolve, reject) => {
        runtime.FS.syncfs(load, error => error ? reject(error) : resolve());
    });
}

async function openRuntime() {
    importScripts(`${RUNTIME}pyodide.js`);
    const runtime = await loadPyodide({ indexURL: RUNTIME });
    const bundle = await fetch("./engine.zip?v=13");
    if (!bundle.ok) throw new Error("No se pudo cargar el análisis MIDI.");
    runtime.FS.writeFile("/engine.zip", new Uint8Array(await bundle.arrayBuffer()));
    runtime.runPython("import sys; sys.path.insert(0, '/engine.zip')");
    try {
        runtime.runPython("import sqlite3");
    } catch {
        await runtime.loadPackage("sqlite3");
    }
    runtime.FS.mkdir("/history");
    let persistent = false;
    try {
        runtime.FS.mount(runtime.FS.filesystems.IDBFS, {}, "/history");
        await sync(runtime, true);
        persistent = true;
    } catch {
        // El análisis sigue disponible si el navegador bloquea el almacenamiento.
    }
    runtime.runPython("from web_engine import run_request");
    return { runtime, persistent };
}

let opening;
let queue = Promise.resolve();

self.onmessage = ({ data: { id, action, settings, reference, importedMidi } }) => {
    queue = queue.then(async () => {
        try {
            opening ??= openRuntime();
            const engine = await opening;
            const { runtime } = engine;
            if (reference) runtime.FS.writeFile("/reference.mid", new Uint8Array(reference));
            if (importedMidi) runtime.FS.writeFile("/import.mid", new Uint8Array(importedMidi));
            runtime.globals.set("request", JSON.stringify({ action, ...settings }));
            const result = JSON.parse(runtime.runPython("run_request(request)"));
            if (result.hasMIDI) result.midi = runtime.FS.readFile("/export.mid");
            if (action === "capture" && settings.exercise && engine.persistent) {
                try {
                    await sync(runtime, false);
                } catch {
                    engine.persistent = false;
                }
            }
            result.persistent = engine.persistent;
            postMessage({ id, result });
        } catch (error) {
            postMessage({ id, error: error.message.split("\n").filter(Boolean).at(-1) });
        }
    });
};
