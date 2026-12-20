import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipFile;
import vendor.cn.zbx1425.mtrsteamloco.org.mozilla.javascript.*;

/** Exercise real ANTE Rhino, display_helper.js and Minecraft fonts without a GPU. */
class LedSmokeTest {
    public static class GameResources implements AutoCloseable {
        public String id(String id){return id;}
        public void close() throws Exception {jar.close();}
        final ZipFile jar;
        final Path assets, pack;
        GameResources(String[] args) throws Exception {
            pack=Path.of(args[0],"assets"); jar=new ZipFile(args[1]); assets=Path.of(args[2]);
        }
        public java.io.InputStream readStream(String id) throws Exception {
            String key=id.replace(':','/');
            if(key.equals("minecraft/font/unifont.zip")) return Files.newInputStream(assets.resolve("objects/a6/a661b5622172ea1ce1fa9ec78fad484d118e5689"));
            if(key.startsWith("tokyu2020/")) return Files.newInputStream(pack.resolve(key));
            if(key.startsWith("mtrsteamloco/")) return getClass().getResourceAsStream("/assets/"+key);
            return jar.getInputStream(jar.getEntry("assets/"+key));
        }
        public String readString(String id) throws Exception {
            try(var s=readStream(id)){return new String(s.readAllBytes(),StandardCharsets.UTF_8);}
        }
    }
    public static void main(String[] args) throws Exception {
        Context cx=Context.enter();
        try(var resources=new GameResources(args)) {
            cx.setLanguageVersion(Context.VERSION_ES6);
            for (boolean mini : new boolean[]{false, true}) {
                testVariant(cx, resources, mini, false);
                testVariant(cx, resources, mini, true);
            }
        } finally {Context.exit();}
    }
    static void testVariant(Context cx, GameResources resources, boolean mini, boolean dynamic) throws Exception {
            Scriptable scope=cx.initStandardObjects();
            ScriptableObject.putProperty(scope,"miniTest",mini);
            ScriptableObject.putProperty(scope,"dynamicTest",dynamic);
            ScriptableObject.putProperty(scope,"Resources",Context.javaToJS(resources,scope));
            cx.evaluateString(scope,"""
                function check(ok,msg) {if (!ok) throw new Error(msg);}
                var uploads=0, closes=0, draws=[], models=0;
                function RawMeshBuilder(size,type,texture) {
                    if(type==='exterior')check(String(texture)==='mtr:tokyu_2020/tokyu_6020.png','seat atlas');
                    this.n=0;
                    this.vertex=function(x,y,z){check(isFinite(x+y+z),'vertex');this.n++;return this;};
                    this.uv=function(u,v){check(u>=0&&u<=1&&v>=0&&v<=1,'UV');return this;};
                    this.color=this.normal=this.endVertex=function(){return this;};
                    this.getMesh=function(){return this.n;};
                }
                function RawModel(){this.append=function(n){this.n=n;};this.triangulate=function(){};}
                var ModelManager={uploadVertArrays:function(raw){
                    models++;
                    return {count:raw.n,copyForMaterialChanges:function(){return {replaceAllTexture:function(){}};}};
                }};
                function GraphicsTexture(w,h){
                    this.image=new java.awt.image.BufferedImage(w,h,2);
                    this.graphics=this.image.createGraphics();
                    this.upload=function(){uploads++;};
                    this.close=function(){closes++;this.graphics.dispose();};
                }
                var includes=[];
                function include(id){includes.push(id);}
                ""","mock",1,null);
            String entry=dynamic ? (mini ? "tokyu_6020_mini_4_q1.js" : "tokyu_6020_normal_7_q1.js")
                                 : (mini ? "led_mini.js" : "led.js");
            cx.evaluateString(scope,resources.readString("tokyu2020:scripts/"+entry),entry,1,null);
            cx.evaluateString(scope,"for(var i=0;i<includes.length;i++)eval(String(Resources.readString(includes[i])));","includes",1,null);
            cx.evaluateString(scope,"""
                var route=false, reversed=false, destination=null, terminal=null, platforms=[];
                var cars=dynamicTest ? (miniTest ? 4 : 7) : 1;
                var seats=dynamicTest ? TOKYU_Q1 : {};
                var train={isOnRoute:function(){return false;},isReversed:function(){return reversed;},
                    trainCars:function(){return cars;},getThisRoutePlatformsNextIndex:function(){return 1;},
                    getThisRoutePlatforms:function(){return {size:function(){return platforms.length;},get:function(i){return platforms[i];}};}};
                var ctx={train:{getIsOnRoute:function(){return route;},
                    getThisRoute:function(){return {getDestination:function(i){return destination;}};},
                    getCurrentStationIndex:function(){return 1;},
                    getLastStation:function(){return terminal?{name:terminal}:null;}},
                    drawCarModel:function(model,car,pose){draws.push([model,car]);}};
                var state={};
                function frame(expected){
                    draws=[];renderTrain(ctx,state,train);
                    var offset=dynamicTest ? 1 : 0;
                    check(draws.length===cars+2+offset,'sides + cabs + optional Q1');
                    if(dynamicTest)check(draws[0][1]===(miniTest ? 1 : 2)&&draws[0][0]===expected,'Q1 layout/car');
                    for(var i=0;i<cars;i++)check(draws[i+offset][1]===i,'side car');
                    check(draws[cars+offset][1]===0&&draws[cars+offset+1][1]===cars-1,'cab car');
                }
                check(models===(dynamicTest ? 6 : 3),'only Q1 loads seat meshes');
                var vertices = miniTest ? 1008 : 3024;
                if(dynamicTest)check(seats.AT_DEPOT.count===vertices && seats.ON_ROUTE_FORWARDS.count===vertices &&
                      seats.ON_ROUTE_BACKWARDS.count===vertices,'42 seat cubes per window bay');
                var frontZ=TOKYU_HEAD_HELPER.cfg.slots[0].pos[0][0][2];
                check(Math.abs(frontZ-(miniTest ? 5.07532 : 10.07532))<0.0001,'length-specific front screen');
                check(mcGlyph(0x56de).pixels.length>0 && mcGlyph(48).pixels.length>0,'Minecraft glyphs');
                createTrain(ctx,state,train);frame(seats.AT_DEPOT);frame(seats.AT_DEPOT);
                if(!dynamicTest)for(var n=2;n<=16;n++){cars=n;frame();}
                check(state.lastText==='回送'&&uploads===3,'off-service upload cache');
                var image=state.head.texture.image, white=0;
                for(var x=912;x<1248;x++)for(var y=0;y<96;y++)if(image.getRGB(x,y)===-1)white++;
                check(white>0 && (TOKYU_COLOR.getRGB()&0xffffff)===0xffffff,'white number ink');
                route=true;terminal='目黒|Meguro||metadata';frame(seats.ON_ROUTE_FORWARDS);
                check(['目黒','Meguro'].indexOf(state.lastText)>=0,'native terminal');
                reversed=true;destination='日吉';frame(seats.ON_ROUTE_BACKWARDS);
                check(state.lastText==='日吉','custom destination');
                destination=null;terminal=null;platforms=[{destinationName:'新横浜'}];frame(seats.ON_ROUTE_BACKWARDS);
                check(state.lastText==='新横浜','platform fallback');
                route=false;frame(seats.AT_DEPOT);check(state.lastText==='回送','stale platform data');
                disposeTrain(ctx,state,train);check(closes===3&&models===(dynamicTest ? 6 : 3),'dispose and reuse');
                ""","tests",1,null);
            System.out.println("PASS: "+entry+" ANTE DisplayHelper, white LED, destination fallback, seat isolation.");
    }
}
