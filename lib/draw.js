// Draws the images for the menu bar and the menu.
// Usage: osascript -l JavaScript draw.js < jobs.json, a list of {kind, out, ...}
ObjC.import('AppKit');

const RED = '#FF3B30', COLORS = {grey: '#8E8E93', amber: '#FF9500', red: RED};

function color(hex, alpha = 1) {
    const n = parseInt(hex.slice(1), 16);
    return $.NSColor.colorWithSRGBRedGreenBlueAlpha((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, alpha);
}
const box = (x, y, w, h, r = 0) => $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius($.NSMakeRect(x, y, w, h), r, r);
const circle = (x, y, r) => box(x - r, y - r, 2 * r, 2 * r, r);
function fill(path, hex, alpha) { color(hex, alpha).setFill; path.fill; }
function stroke(path, hex, width, alpha) {
    color(hex, alpha).setStroke;
    path.setLineWidth(width); path.setLineCapStyle(1); path.setLineJoinStyle(1);
    path.stroke;
}
// Points are [x, y], or [x1, y1, x2, y2, x, y] for a curve.
function shape(points, close = true) {
    const p = $.NSBezierPath.bezierPath, at = $.NSMakePoint;
    points.forEach((q, i) => {
        if (!i) p.moveToPoint(at(q[0], q[1]));
        else if (q.length === 2) p.lineToPoint(at(q[0], q[1]));
        else p.curveToPointControlPoint1ControlPoint2(at(q[4], q[5]), at(q[0], q[1]), at(q[2], q[3]));
    });
    if (close) p.closePath;
    return p;
}
// The outline in the same colour rounds the corners.
function solid(points, hex, width) { const p = shape(points); fill(p, hex); stroke(p, hex, width); }
function saved(draw) {
    $.NSGraphicsContext.saveGraphicsState;
    draw();
    $.NSGraphicsContext.restoreGraphicsState;
}

// Drawn in a 12 x 12 box with y going down.
const ICON = {
    clock(c) {
        fill(circle(6, 6, 5.5), c);
        saved(() => {
            $.NSGraphicsContext.currentContext.setCompositingOperation(8);  // destination out: cuts the hands out
            stroke(shape([[6, 2.9], [6, 6.2], [8.2, 7.6]], false), '#000000', 1.5);
        });
    },
    bell(c) {
        solid([[2, 8.4], [3, 7.4, 2.8, 6, 2.9, 4.8], [3.1, 2.8, 4.3, 1.6, 6, 1.6], [7.7, 1.6, 8.9, 2.8, 9.1, 4.8], [9.2, 6, 9, 7.4, 10, 8.4]], c, 1.2);
        solid([[4.4, 10.3], [4.6, 12.1, 7.4, 12.1, 7.6, 10.3]], c, 0.6);
    },
    bubble(c) {
        fill(box(0.5, 1.1, 11, 7.4, 1.7), c);
        solid([[3.4, 8], [6, 8], [3.4, 10.6]], c, 1);
    },
    hourglass(c) {
        solid([[2.4, 1.2], [9.6, 1.2], [9.6, 4, 6.6, 4.6, 6.4, 6], [6.6, 7.4, 9.6, 8, 9.6, 10.8], [2.4, 10.8],
            [2.4, 8, 5.4, 7.4, 5.6, 6], [5.4, 4.6, 2.4, 4, 2.4, 1.2]], c, 1.2);
    },
    moon(c) {
        saved(() => {
            const notBitten = box(-6, -6, 24, 24);
            notBitten.appendBezierPath(circle(8.9, 3.7, 4.4));
            notBitten.setWindingRule(1);  // even-odd: everything but the circle
            notBitten.addClip;
            fill(circle(5.9, 6.2, 5.3), c);
        });
    },
    triangle(c) { solid([[6, 1.6], [11, 10.4], [1, 10.4]], c, 1.6); },
    pin(c) {
        const drop = shape([[6, 0], [8.5, 0, 10.5, 2, 10.5, 4.5], [10.5, 7.5, 7.5, 10, 6, 12], [4.5, 10, 1.5, 7.5, 1.5, 4.5], [1.5, 2, 3.5, 0, 6, 0]]);
        drop.appendBezierPath(circle(6, 4.5, 1.7));
        drop.setWindingRule(1);  // even-odd: leaves the hole open
        fill(drop, c);
    },
    camera(c) {
        fill(box(0, 2.2, 8.2, 7.6, 1.8), c);
        solid([[9.4, 5.2], [11.6, 3.6], [11.6, 8.4], [9.4, 6.8]], c, 0.8);
    },
};
function icon(name, hex, x, top, scale = 1) {
    saved(() => {
        const t = $.NSAffineTransform.transform;
        t.translateXByYBy(x, top);
        t.scaleXByYBy(scale, -scale);
        t.concat;
        ICON[name](hex);
    });
}

// Draws into a PNG of w x h points, at 2x for Retina.
function png(out, w, h, draw) {
    const rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
        null, w * 2, h * 2, 8, 4, true, false, $.NSDeviceRGBColorSpace, 0, 0);
    rep.setSize($.NSMakeSize(w, h));
    saved(() => {
        $.NSGraphicsContext.setCurrentContext($.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep));
        draw();
    });
    rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(out, true);
}

function label(string, size, weight, hex, alpha) {
    const attrs = $.NSMutableDictionary.dictionary;
    attrs.setObjectForKey($.NSFont.monospacedDigitSystemFontOfSizeWeight(size, weight), 'NSFont');  // NSFontAttributeName
    attrs.setObjectForKey(color(hex, alpha), 'NSColor');  // NSForegroundColorAttributeName
    const text = $.NSString.alloc.initWithUTF8String(string), {width, height} = text.sizeWithAttributes(attrs);
    return {w: width, draw: (x, middle) => text.drawAtPointWithAttributes($.NSMakePoint(x, middle - height / 2), attrs)};
}

// The menu bar pill, in the same style as gimlet's.
function pill({out, icon: name, color: tint, title, extra, time, next, next_color, width, fg}) {
    const H = 18, PAD = 8, GAP = 5, ICON_W = 12;
    const text = (string, alpha = 0.85) => label(string, 12, 0.23, fg, alpha);
    const after = [];  // what follows the title, as [gap before, item]
    if (extra) after.push([GAP, text(extra)]);
    if (time) after.push([GAP, text(time, 0.65)]);
    if (next) {
        const soon = next_color !== 'grey';
        after.push([GAP + 2, {w: 1, draw: x => fill(box(x, 4, 1, 10), fg, 0.35)}]);
        after.push([GAP + 2, soon ? label('→ ' + next, 12, 0.4, COLORS[next_color], 1) : text('→ ' + next)]);
    }
    const rest = PAD + ICON_W + GAP + after.reduce((sum, [gap, item]) => sum + gap + item.w, 0) + PAD;
    // Shortens the title until the pill fits. Array.from keeps emoji whole.
    const letters = Array.from(title);
    let shown = text(title);
    while (rest + shown.w > width && letters.length > 1) {
        letters.pop();
        shown = text(letters.join('').trimEnd() + '…');
    }
    const w = Math.ceil(rest + shown.w);
    png(out, w, H, () => {
        const outline = box(0.5, 0.5, w - 1, H - 1, (H - 1) / 2);
        fill(outline, fg, 0.1);
        stroke(outline, fg, 1, 0.4);
        icon(name, COLORS[tint], PAD, (H + 12) / 2);
        let x = PAD + ICON_W + GAP;
        shown.draw(x, H / 2);
        x += shown.w;
        after.forEach(([gap, item]) => { item.draw(x + gap, H / 2); x += gap + item.w; });
    });
}

// Today as a timeline from 08 to 17, or wider if a meeting falls outside.
function strip({out, now, blocks, texts, fg}) {
    // SwiftBar puts two spaces between a line's image and its text.
    const widths = texts.map(([image, size, text]) => image + label('  ' + text, size, size > 11 ? 0.4 : 0, fg).w);
    const W = Math.ceil(Math.max(280, ...widths)), H = 30;
    const from = Math.min(8, ...blocks.map(b => Math.floor(b[0]))), to = Math.max(17, ...blocks.map(b => Math.ceil(b[1])));
    const at = hour => (hour - from) / (to - from) * W;
    png(out, W, H, () => {
        fill(box(0, 14, W, 12, 3), fg, 0.1);
        blocks.forEach(([start, end, hex]) =>
            fill(box(at(start) + 0.5, 14, Math.max(at(end) - at(start) - 1, 2), 12, 2.5), hex, end <= now ? 0.4 : 1));
        if (now >= from && now <= to) fill(box(Math.min(at(now), W - 2), 11, 2, 18, 1), RED);
        const step = to - from > 12 ? 4 : 2;
        for (let hour = Math.ceil(from / step) * step; hour < to; hour += step) {
            const name = label(String(hour).padStart(2, '0'), 9, 0, fg, 0.55);
            name.draw(Math.min(at(hour), W - name.w), 5);
        }
    });
}

// Set in to line up with the meeting's title.
const symbol = name => ({out}) => png(out, 32, 14, () => icon(name, COLORS.grey, 20, 12.5, 11 / 12));

const KINDS = {
    pill, strip,
    dot: ({out, color: hex}) => png(out, 12, 12, () => fill(circle(4, 6, 4), hex)),
    blank: ({out}) => png(out, 12, 12, () => {}),
    triangle: ({out}) => png(out, 12, 12, () => icon('triangle', RED, 0, 12)),
    time: symbol('clock'),
    pin: symbol('pin'),
    camera: symbol('camera'),
};

function run() {
    const input = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
    JSON.parse($.NSString.alloc.initWithDataEncoding(input, 4).js).forEach(job => KINDS[job.kind](job));  // 4: UTF-8
}
