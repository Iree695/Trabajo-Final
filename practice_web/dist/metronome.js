const DEFAULT_METERS = [{ measure: 1, quarter: 0, numerator: 4, denominator: 4 }];

export function meterAt(meters, measure) {
    const changes = meters?.length ? meters : DEFAULT_METERS;
    return changes.findLast(meter => meter.measure <= measure) ?? changes[0];
}

function quartersPerMeasure(meter) {
    return 4 * meter.numerator / meter.denominator;
}

function measureStart(meter, measure) {
    return meter.quarter + (measure - meter.measure) * quartersPerMeasure(meter);
}

export function pulsesPerMeasure(meter) {
    const compound = meter.denominator >= 8 && meter.numerator >= 6 && meter.numerator % 3 === 0;
    return compound ? meter.numerator / 3 : meter.numerator;
}

export function countInDuration(meter, tempo) {
    return quartersPerMeasure(meter) * 60 / tempo;
}

export function scoreDuration(meters, first, last, tempo) {
    const start = measureStart(meterAt(meters, first), first);
    const end = measureStart(meterAt(meters, last + 1), last + 1);
    return (end - start) * 60 / tempo;
}

export function* scoreBeats(meters, first, tempo, last = Infinity, includeCountIn = false) {
    const firstMeter = meterAt(meters, first);
    if (includeCountIn) {
        const count = pulsesPerMeasure(firstMeter);
        const step = countInDuration(firstMeter, tempo) / count;
        for (let beat = 0; beat < count; beat += 1) {
            yield { seconds: (beat - count) * step, pulse: beat + 1, count, meter: firstMeter, countIn: true };
        }
    }
    const origin = measureStart(firstMeter, first);
    for (let measure = first; measure <= last; measure += 1) {
        const meter = meterAt(meters, measure);
        const start = measureStart(meter, measure);
        const end = measureStart(meterAt(meters, measure + 1), measure + 1);
        const count = pulsesPerMeasure(meter);
        const step = quartersPerMeasure(meter) / count;
        for (let beat = 0; beat < count; beat += 1) {
            const quarter = start + beat * step;
            if (quarter >= end) break;
            yield { seconds: (quarter - origin) * 60 / tempo, measure, pulse: beat + 1, count, meter };
        }
    }
}
