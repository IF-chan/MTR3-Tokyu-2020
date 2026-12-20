// Tokyu 2020 / 3020 / 6020 LED and optional Q1 seat overlay (ANTE 1.1.0).
// Original body model: NonPlayerCharacter. This overlay does not replace it.
include(Resources.id("mtrsteamloco:scripts/display_helper.js"));
include(Resources.id(typeof TOKYU_MINI === "undefined"
    ? "tokyu2020:scripts/led_geometry.js" : "tokyu2020:scripts/led_geometry_mini.js"));
include(Resources.id("tokyu2020:scripts/minecraft_font.js"));
if (typeof TOKYU_Q1_CONFIG !== "undefined") include(Resources.id("tokyu2020:scripts/qseat.js"));

var TOKYU_CYCLE_MS = 4000;
var TOKYU_COLOR = new java.awt.Color(0xFFFFFF);

function liveTrain(train, ctx) {
    var nativeTrain = ctx == null ? null : ctx.train;
    if (nativeTrain == null && typeof train.mtrTrain === "function") nativeTrain = train.mtrTrain();
    return nativeTrain;
}

function inService(train, nativeTrain) {
    return nativeTrain != null && typeof nativeTrain.getIsOnRoute === "function"
        ? nativeTrain.getIsOnRoute() : train.isOnRoute();
}

function destinationLanguages(train, ctx) {
    var nativeTrain = liveTrain(train, ctx);
    var onRoute = inService(train, nativeTrain);
    if (!onRoute) return ["回送"];
    var value = null;
    // Use the live TrainClient destination, as MTR's native text renderer
    // does. ANTE's route-platform lookup can be empty despite being on-route;
    // an empty lookup must not immediately force the out-of-service label.
    if (nativeTrain != null) {
        var route = nativeTrain.getThisRoute();
        if (route != null) value = route.getDestination(nativeTrain.getCurrentStationIndex());
        if (value == null || String(value).trim().length === 0) {
            var lastStation = nativeTrain.getLastStation();
            if (lastStation != null) value = lastStation.name;
        }
    }
    // Retain the normal-length train's established ANTE lookup as fallback
    // when native client destination information has not arrived yet.
    if (value == null || String(value).trim().length === 0) {
        var platforms = train.getThisRoutePlatforms();
        if (platforms != null && platforms.size() > 0) {
            var index = train.getThisRoutePlatformsNextIndex();
            index = Math.max(0, Math.min(index, platforms.size() - 1));
            value = platforms.get(index).destinationName;
        }
    }
    if (value == null) return ["回送"];
    var segments = String(value).split("||")[0].split("|");
    var result = [];
    for (var i = 0; i < segments.length; i++) {
        var text = segments[i].trim();
        if (text.length && result.indexOf(text) < 0) result.push(text);
    }
    return result.length ? result : ["回送"];
}

function paintSlot(display, slot, text) {
    var name = slot.name, width = slot.texArea[2], height = slot.texArea[3];
    var g = display.graphicsFor(name);
    g.setColor(java.awt.Color.BLACK);
    g.fillRect(0, 0, width, height);
    // Original displayMaxLineHeight: 1.5 model units, at 48 px/unit.
    mcPaintText(g, text, width, height, 72);
}

function createTrain(ctx, state, train) {
    state.side = TOKYU_SIDE_HELPER.create();
    state.head = TOKYU_HEAD_HELPER.create();
    state.tail = TOKYU_TAIL_HELPER.create();
    state.lastText = null;
}

function renderTrain(ctx, state, train) {
    if (!state.side) createTrain(ctx, state, train);
    var languages = destinationLanguages(train, ctx);
    var text = languages[Math.floor(Date.now() / TOKYU_CYCLE_MS) % languages.length];
    if (text !== state.lastText) {
        paintSlot(state.side, TOKYU_SIDE_HELPER.cfg.slots[0], text);
        paintSlot(state.head, TOKYU_HEAD_HELPER.cfg.slots[0], text);
        paintSlot(state.tail, TOKYU_TAIL_HELPER.cfg.slots[0], text);
        paintSlot(state.head, TOKYU_HEAD_HELPER.cfg.slots[1], "000");
        paintSlot(state.tail, TOKYU_TAIL_HELPER.cfg.slots[1], "000");
        state.side.upload();
        state.head.upload();
        state.tail.upload();
        state.lastText = text;
    }
    if (typeof TOKYU_Q1_CONFIG !== "undefined") drawQSeat(ctx, train, inService(train, liveTrain(train, ctx)));
    var cars = train.trainCars();
    for (var car = 0; car < cars; car++) ctx.drawCarModel(state.side.model, car, null);
    if (cars > 0) {
        ctx.drawCarModel(state.head.model, 0, null);
        ctx.drawCarModel(state.tail.model, cars - 1, null);
    }
}

function disposeTrain(ctx, state, train) {
    if (state.side) state.side.close();
    if (state.head) state.head.close();
    if (state.tail) state.tail.close();
    state.side = state.head = state.tail = null;
}
