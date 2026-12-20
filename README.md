# MTR3-Tokyu-2020
东急 2020 / 3020 / 6020 系列的 MTR3 移植。当前提供普通和迷你两款 **3020 系涂装的 8 节验证车**，用于检查各类车厢，不对应真实运营编组。

## 游戏中使用

将 `[MTR3] Tokyu 2020 Series` 整个目录复制到 Minecraft 的 `resourcepacks` 并启用。测试目标为 Minecraft 1.20.1、MTR Fabric 3.6.7.4 和 ANTE 1.1.0。脚本使用 `tokyu2020` 命名空间，不依赖东急 5000 系资源包。

两款车型均需手动设置 **8 节**。MTR 不会自动锁定编组长度。

### 迷你型

选择 **东急 3020 系 · 迷你 8 节验证车 (Q-Seat 1+2)**（`tokyu_3020_mini_8car_test`）。车长参数 9，中心间距 10 方块，继承 `k_train_mini` 的转向架配置。每侧保留两个双开门口和一个中央窗段，驾驶室、贯通端和端部屏幕向车内移动 5 方块。

车序：首车 → 单弓 A → 无弓中间车 → Q-Seat 形式 1 → Q-Seat 形式 2 → 无弓中间车 → 单弓 B → 尾车。单弓 A、B 分别位于模型 Z=−52、+52，两种 Q-Seat 保留双弓，空调均居中。第 4 节动态座椅和第 5 节固定纵排座椅均只保留中央窗段和车端座椅。

### 普通型

选择 **东急 3020 系 · 8 节验证车 (Q-Seat 1+2)**（`tokyu_3020_8car_test`）。每节长度参数为 19，中心间距 20 方块。

| 车位 | 车厢 | 受电弓（模型 Z） |
|---|---|---|
| 1 | 驾驶室首车 | 无 |
| 2 | 单弓 A | −120，未翻转 |
| 3 | 普通中间车 | 无 |
| 4 | Q-Seat 形式 1，运营时横排并随方向切换，非运营时纵排 | ±120 |
| 5 | Q-Seat 形式 2，固定纵排 | ±120 |
| 6 | 单弓 B | +120，翻转 |
| 7 | 双弓中间车 | ±120 |
| 8 | 驾驶室尾车 | 无 |

## 移植说明

- 原包只有 6020 系提供 Q-Seat。以 3020 的 2304×2304 贴图为底，仅在空白处补入 6020 的 Q-Seat 专用 UV，保留两种 Q-Seat 原有的双弓。模型 UV 基准为 576×576。
- MTR3 原生绘制车身、转向架、门、灯和固定座椅。车门动画行程取 11（原 10.9），普通型沿用 `k_train_small` 转向架位置 ±6（原 ±6.5）及 SP1900 贯通道，行驶声为原配置 `s_train` 42 段。未修改上下车逻辑。
- ANTE 负责白色动态 LED（含固定 `000`、每 4 秒轮换语言、非运营显示“回送”）和第 4 节可切换的窗间座椅。MTR3 不提供原包的 `AT_DEPOT` 渲染条件，以非运营状态近似。未启用 ANTE 时这两部分不会绘制。
- 建议在游戏里检查：第 4、5 节专用门片与内饰、出库及折返时第 4 节座椅朝向、两侧开门、首尾灯与倾斜屏幕的位置。

## 从仓库根目录重建和验证

需要 Python 3.9+、Pillow（`python -m pip install Pillow`），脚本测试另需 JDK 17+ 和本地游戏资源。构建只读取原 ZIP；保留仓库内手写的 `led.js`、`minecraft_font.js`、`qseat.js`。

```powershell
$source='D:\Game\KivotosRailway_1.20.1\资源包\#日本\Tokyu_2020_3020_6020_Series_V1.0.zip'
$mc='D:\Game\KivotosRailway_1.20.1\.minecraft'
$game="$mc\versions\KR-Minecraft-1.20.1"
python -B scripts/build_body.py $source
python -B tests/validate_pack.py $source -v
java --class-path "$game\mods\MTR-ANTE-1.1.0+1.20.1.jar" tests/LedSmokeTest.java '[MTR3] Tokyu 2020 Series' "$game\KR-Minecraft-1.20.1.jar" "$mc\assets"
```

结构测试逐车检查模型、贴图、门灯、车端、受电弓、座椅和 LED 几何。脚本测试使用 ANTE 的 Rhino、DisplayHelper 和 Minecraft 字形，模拟 GPU 与列车状态，不能代替游戏内验收。

原始模型、贴图与封面由 **NonPlayerCharacter** 制作。仓库代码许可证不代表第三方资产的再分发授权。
