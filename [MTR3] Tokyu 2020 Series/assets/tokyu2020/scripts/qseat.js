// Only Q1 window seats switch. End seats and the entire Q2 car are native.
function loadQSeat() {
    var spec = JSON.parse(String(Resources.readString(Resources.id('tokyu2020:scripts/qseat.json'))));
    var placement = typeof TOKYU_MINI === 'undefined' ? spec : TOKYU_MINI;
    var models = {car: placement.car};
    var texture = Resources.id('mtr:tokyu_2020/tokyu_3020.png');
    for (var condition in placement.layouts) {
        var builder = new RawMeshBuilder(4, 'exterior', texture);
        var rows = placement.layouts[condition];
        for (var r = 0; r < rows.length; r++) {
            var faces = spec.meshes[rows[r][0]];
            var sign = rows[r][1] ? -1 : 1;
            var offset = rows[r][2] / 16;
            for (var j = 0; j < faces.length; j++) {
                // Four XYZ vertices, normal, UV rectangle (see build_seats).
                var f = faces[j];
                for (var i = 0; i < 4; i++) {
                    builder.vertex(sign*f[3*i], f[3*i+1], sign*f[3*i+2]-offset)
                        .normal(sign*f[12], f[13], sign*f[14])
                        .uv(i < 2 ? f[15] : f[17], i === 0 || i === 3 ? f[16] : f[18])
                        .endVertex();
                }
            }
        }
        var raw = new RawModel();
        raw.append(builder.getMesh());
        raw.triangulate();
        models[condition] = ModelManager.uploadVertArrays(raw);
    }
    return models;
}

var TOKYU_Q1 = loadQSeat();
function drawQSeat(ctx, train, onRoute) {
    if (train.trainCars() <= TOKYU_Q1.car) return;
    var layout = !onRoute ? 'AT_DEPOT' : train.isReversed() ? 'ON_ROUTE_BACKWARDS' : 'ON_ROUTE_FORWARDS';
    ctx.drawCarModel(TOKYU_Q1[layout], TOKYU_Q1.car, null);
}
