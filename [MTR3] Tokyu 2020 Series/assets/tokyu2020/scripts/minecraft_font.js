// Minecraft 1.20.1 bitmap/Unihex glyphs, read from the active resource manager.
// No redistributed Minecraft textures, system fonts or anti-aliased outlines.
var MC_GLYPHS = {};
var MC_HEX = null;
var MC_FONT_READY = false;
function mcReadImage(id) {
    var stream = Resources.readStream(Resources.id(id));
    try { return javax.imageio.ImageIO.read(stream); } finally { stream.close(); }
}
function mcLoadBitmapFonts() {
    if (MC_FONT_READY) return;
    var cfg = JSON.parse(String(Resources.readString(Resources.id("minecraft:font/include/default.json"))));
    for (var p = 0; p < cfg.providers.length; p++) {
        var provider = cfg.providers[p];
        if (provider.type !== "bitmap") continue;
        var id = provider.file.split(":");
        var image = mcReadImage(id[0] + ":textures/" + id[1]);
        var rows = [];
        for (var rowIndex=0;rowIndex<provider.chars.length;rowIndex++) {
            var row=[], raw=provider.chars[rowIndex];
            for(var ci=0;ci<raw.length;ci++) {var cp=raw.codePointAt(ci);row.push(cp);if(cp>65535)ci++;}
            rows.push(row);
        }
        var cw = image.getWidth() / rows[0].length, ch = image.getHeight() / rows.length;
        var logicalHeight = provider.height || 8;
        for (var y = 0; y < rows.length; y++) {
            for (var x = 0; x < rows[y].length; x++) {
                var code = rows[y][x];
                if (!code || MC_GLYPHS[code]) continue;
                var pixels = [], right = -1;
                for (var gy = 0; gy < ch; gy++) for (var gx = 0; gx < cw; gx++) {
                    if ((image.getRGB(x*cw+gx,y*ch+gy) >>> 24) > 0) {
                        pixels.push([gx*logicalHeight/ch,gy*logicalHeight/ch]);
                        right = Math.max(right,gx);
                    }
                }
                MC_GLYPHS[code] = {pixels:pixels, pixel:logicalHeight/ch,
                    advance:Math.floor((right+1)*logicalHeight/ch+0.5)+1,
                    top:7-provider.ascent};
            }
        }
    }
    MC_GLYPHS[32] = {pixels:[],pixel:1,advance:4,top:0};
    MC_FONT_READY = true;
}
function mcLoadHex() {
    if (MC_HEX !== null) return;
    MC_HEX = {};
    var stream = Resources.readStream(Resources.id("minecraft:font/unifont.zip"));
    var zip = new java.util.zip.ZipInputStream(stream);
    try {
        var entry;
        while ((entry = zip.getNextEntry()) !== null) {
            if (!String(entry.getName()).endsWith(".hex")) continue;
            var reader = new java.io.BufferedReader(new java.io.InputStreamReader(zip, "UTF-8"));
            var line;
            while ((line = reader.readLine()) !== null) {
                var parts = String(line).split(":");
                if (parts.length === 2) MC_HEX[parseInt(parts[0],16)] = parts[1];
            }
            zip.closeEntry();
        }
    } finally { zip.close(); }
}
function mcGlyph(code) {
    mcLoadBitmapFonts();
    if (MC_GLYPHS[code]) return MC_GLYPHS[code];
    mcLoadHex();
    var hex = MC_HEX[code];
    if (!hex) return MC_GLYPHS[63];
    var width = hex.length / 4, pixels = [], left = width, right = -1;
    for (var y = 0; y < 16; y++) {
        for (var x = 0; x < width; x++) {
            var nibble = parseInt(hex.charAt(y*width/4+Math.floor(x/4)),16);
            if ((nibble & (8 >> (x%4))) !== 0) {
                pixels.push([x,y]);left=Math.min(left,x);right=Math.max(right,x);
            }
        }
    }
    // Vanilla CJK width overrides (include/unifont.json).
    if ((code>=0x3001&&code<=0x30ff)||(code>=0x3200&&code<=0x9fff)||
        (code>=0xf900&&code<=0xfaff)||(code>=0xff01&&code<=0xff5e)) {left=0;right=15;}
    else if(code>=0xac00&&code<=0xd7af){left=0;right=14;}
    for(var i=0;i<pixels.length;i++) pixels[i]=[(pixels[i][0]-left)/2,pixels[i][1]/2];
    var glyph={pixels:pixels,pixel:0.5,advance:(right-left+1)/2+1,top:-1};
    MC_GLYPHS[code]=glyph;
    return glyph;
}
function mcTextLayout(text,width,height,maxInkHeight) {
    var glyphs=[], advance=0, minX=Infinity, maxX=-Infinity, minY=Infinity, maxY=-Infinity;
    for(var i=0;i<text.length;i++) {
        var cp=text.codePointAt(i);if(cp>65535)i++;
        var glyph=mcGlyph(cp);glyphs.push(glyph);
        for(var p=0;p<glyph.pixels.length;p++) {
            var pt=glyph.pixels[p];
            minX=Math.min(minX,advance+pt[0]);maxX=Math.max(maxX,advance+pt[0]+glyph.pixel);
            minY=Math.min(minY,pt[1]+glyph.top);maxY=Math.max(maxY,pt[1]+glyph.top+glyph.pixel);
        }
        advance+=glyph.advance;
    }
    if(minX===Infinity) return {glyphs:glyphs,scale:2,x:0,y:0,minX:0,maxX:0,minY:0,maxY:0};
    // Cap physical ink height instead of filling the entire screen. Center the
    // visible pixels, not a nominal font baseline (Unihex has a different top).
    var scale=Math.max(2,Math.floor(Math.min((width-12)/Math.max(1,maxX-minX),
        Math.min(height-8,maxInkHeight)/(maxY-minY))/2)*2);
    return {glyphs:glyphs,scale:scale,x:Math.round((width-(maxX-minX)*scale)/2-minX*scale),
        y:Math.round((height-(maxY-minY)*scale)/2-minY*scale),minX:minX,maxX:maxX,minY:minY,maxY:maxY};
}
function mcPaintText(g,text,width,height,maxInkHeight) {
    var layout=mcTextLayout(text,width,height,maxInkHeight);
    var glyphs=layout.glyphs,scale=layout.scale,x=layout.x,y=layout.y;
    g.setColor(TOKYU_COLOR);
    g.setClip(0,0,width,height);
    for(var j=0;j<glyphs.length;j++) {
        var glyph=glyphs[j];
        for(var k=0;k<glyph.pixels.length;k++) {
            var pt=glyph.pixels[k];
            g.fillRect(Math.round(x+pt[0]*scale),Math.round(y+(pt[1]+glyph.top)*scale),
                Math.max(1,Math.round(glyph.pixel*scale)),Math.max(1,Math.round(glyph.pixel*scale)));
        }
        x+=glyph.advance*scale;
    }
    g.setClip(null);
}
