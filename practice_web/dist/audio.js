export class PianoAudio {
    context = null;
    output = null;
    voices = new Map();
    pedal = new Set();

    async activate() {
        if (!this.context) {
            this.context = new AudioContext();
            this.output = this.context.createGain();
            this.output.gain.value = 0.53;
            this.output.connect(this.context.destination);
        }
        await this.context.resume();
    }

    play(data) {
        if (!this.context || this.context.state !== "running") return;
        const [status, pitch, velocity] = data;
        const kind = status & 0xf0;
        const channel = status & 15;
        const key = channel * 128 + pitch;
        if (kind === 0x90 && velocity > 0) {
            this.release(key);
            const voice = this.note(440 * 2 ** ((pitch - 69) / 12), velocity / 127);
            this.voices.set(key, { ...voice, channel, held: true });
        } else if (kind === 0x80 || kind === 0x90) {
            const voice = this.voices.get(key);
            if (voice && this.pedal.has(channel)) voice.held = false;
            else this.release(key);
        } else if (kind === 0xb0 && pitch === 64) {
            if (velocity >= 64) this.pedal.add(channel);
            else {
                this.pedal.delete(channel);
                for (const [id, voice] of this.voices) {
                    if (voice.channel === channel && !voice.held) this.release(id);
                }
            }
        } else if (kind === 0xb0 && (pitch === 120 || pitch === 123)) {
            for (const [id, voice] of this.voices) {
                if (voice.channel === channel) this.release(id);
            }
        }
    }

    note(frequency, intensity) {
        const now = this.context.currentTime;
        const gain = this.context.createGain();
        const fundamental = this.context.createOscillator();
        const overtone = this.context.createOscillator();
        const overtoneGain = this.context.createGain();
        fundamental.type = "triangle";
        fundamental.frequency.value = frequency;
        overtone.frequency.value = frequency * 2;
        overtoneGain.gain.value = 0.18;
        gain.gain.setValueAtTime(0, now);
        gain.gain.linearRampToValueAtTime(intensity * 0.21, now + 0.007);
        gain.gain.setTargetAtTime(intensity * 0.045, now + 0.03, 0.26);
        fundamental.connect(gain);
        overtone.connect(overtoneGain).connect(gain);
        gain.connect(this.output);
        fundamental.start(now);
        overtone.start(now);
        return { gain, oscillators: [fundamental, overtone] };
    }

    release(key) {
        const voice = this.voices.get(key);
        if (!voice) return;
        const now = this.context.currentTime;
        const volume = voice.gain.gain;
        if (typeof volume.cancelAndHoldAtTime === "function") {
            volume.cancelAndHoldAtTime(now);
        } else {
            const level = volume.value;
            volume.cancelScheduledValues(now);
            volume.setValueAtTime(level, now);
        }
        volume.setTargetAtTime(0, now, 0.025);
        for (const oscillator of voice.oscillators) oscillator.stop(now + 0.13);
        this.voices.delete(key);
    }

    silence() {
        for (const key of this.voices.keys()) this.release(key);
        this.pedal.clear();
    }

    click(at, accent = false) {
        if (!this.context || this.context.state !== "running") return;
        const oscillator = this.context.createOscillator();
        const gain = this.context.createGain();
        oscillator.frequency.value = accent ? 1320 : 930;
        gain.gain.setValueAtTime(0.13, at);
        gain.gain.exponentialRampToValueAtTime(0.001, at + 0.042);
        oscillator.connect(gain).connect(this.output);
        oscillator.start(at);
        oscillator.stop(at + 0.045);
    }
}
