// The settings window.
// Usage: osascript -l JavaScript form.js < {form, error, colors}. The links are secret, so they don't go on the command line.
// Prints the new values as JSON on Save; exits with 2 on Cancel. osascript itself exits with 1 on errors.
ObjC.import('AppKit');
ObjC.import('stdlib');

function run() {
    const input = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
    const {form, error, colors} = JSON.parse($.NSString.alloc.initWithDataEncoding(input, 4).js);  // 4: UTF-8

    // Brings the window to the front, even when run from the menu bar.
    const app = $.NSApplication.sharedApplication;
    app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    app.activateIgnoringOtherApps(true);
    // Cmd+V and the like only work when there is an Edit menu.
    const bar = $.NSMenu.alloc.init, item = $.NSMenuItem.alloc.init, edit = $.NSMenu.alloc.initWithTitle('Edit');
    [['Undo', 'undo:', 'z'], ['Cut', 'cut:', 'x'], ['Copy', 'copy:', 'c'], ['Paste', 'paste:', 'v'], ['Select All', 'selectAll:', 'a']]
        .forEach(([title, action, key]) => edit.addItemWithTitleActionKeyEquivalent(title, action, key));
    item.submenu = edit;
    bar.addItem(item);
    app.mainMenu = bar;

    const alert = $.NSAlert.alloc.init;
    alert.messageText = 'upnext settings';
    alert.informativeText = error || 'Paste the ICS link of each calendar. The README shows where to find it.';
    alert.icon = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription(error ? 'exclamationmark.triangle' : 'calendar', $());
    alert.addButtonWithTitle('Save');
    alert.addButtonWithTitle('Cancel');

    const W = 560, ROW = 30;
    const numbers = [
        ['interval', 'Update every', 'minutes'],
        ['amber', 'Amber from', 'minutes before a meeting'],
        ['red', 'Red from', 'minutes before a meeting'],
        ['width', 'Maximum width', 'points'],
    ];
    // At least four lines, and always an empty one.
    const calendars = form.calendars.slice();
    do calendars.push({name: '', link: '', color: colors[calendars.length % colors.length]}); while (calendars.length < 4);

    let y = (calendars.length + numbers.length + 2) * ROW + 12;
    const view = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, W, y));
    const order = [];
    const text = (string, x, w, soft) => {
        const l = $.NSTextField.labelWithString(string);
        l.frame = $.NSMakeRect(x, y + 3, w, 20);
        if (soft) l.textColor = $.NSColor.secondaryLabelColor;
        view.addSubview(l);
    };
    const field = (value, x, w, hint = '') => {
        const f = $.NSTextField.alloc.initWithFrame($.NSMakeRect(x, y, w, 24));
        f.stringValue = String(value);
        f.placeholderString = hint;
        f.cell.usesSingleLineMode = true;
        f.cell.scrollable = true;
        view.addSubview(f);
        order.push(f);
        return f;
    };
    y -= ROW;
    text('Name', 0, 110, true);
    text('ICS link', 120, 320, true);
    text('Colour', 450, 110, true);
    const rows = calendars.map((c, i) => {
        y -= ROW;
        const name = field(c.name, 0, 110, i ? '' : 'Work'), link = field(c.link, 120, 320, 'https://…/calendar.ics');
        const color = $.NSPopUpButton.alloc.initWithFramePullsDown($.NSMakeRect(448, y - 1, 112, 26), false);
        colors.forEach(title => color.addItemWithTitle(title));
        color.selectItemWithTitle(c.color);
        view.addSubview(color);
        return {name, link, color};
    });
    y -= 12;
    const values = numbers.map(([key, title, unit]) => {
        y -= ROW;
        text(title, 0, 115);
        text(unit, 190, 300, true);
        return [key, field(form[key], 120, 60)];
    });
    y -= ROW;
    text('Hide titles with', 0, 115);
    values.push(['hide', field(form.hide, 120, 320, 'lunch, focus time')]);

    // Tab moves through the fields.
    order.forEach((f, i) => f.nextKeyView = order[(i + 1) % order.length]);
    alert.accessoryView = view;
    alert.layout;
    alert.window.initialFirstResponder = order[0];
    if (alert.runModal !== $.NSAlertFirstButtonReturn) $.exit(2);

    const typed = f => f.stringValue.js.trim();
    const result = Object.fromEntries(values.map(([key, f]) => [key, typed(f)]));
    result.calendars = rows.map(r => ({name: typed(r.name), link: typed(r.link), color: r.color.titleOfSelectedItem.js}));
    return JSON.stringify(result);
}
