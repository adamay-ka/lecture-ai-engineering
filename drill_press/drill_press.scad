// =====================================================================
//  ハンドドリル用 卓上ボール盤スタンド (上下動のみ)
//  OpenSCAD パラメトリックモデル
//
//  使い方:  openscad -D 'part="carriage"' -o carriage.stl drill_press.scad
//  part = "assembly" | "base" | "carriage" | "head" | "lever" | "link"
//         | "spacer" | "collar"
//  単位: mm   座標: 2本のシャフト中心を結ぶ線 = Y0, ドリル軸 = Y+drill_y
// =====================================================================

part = "assembly";

/* ---------- 主要パラメータ ---------- */
collar_d   = 43;     // ドリルの首(ユーロカラー)径。多くの電動ドリルは43mm
collar_clr = 0.4;    // カラー穴のすき間
shaft_d    = 16;     // リニアシャフト径
shaft_clr  = 0.25;   // シャフト穴すき間(プリンタに合わせ調整)
lm_od      = 28;     // LM16UU 外径
lm_clr     = 0.15;   // ベアリング穴すき間
shaft_len  = 400;    // シャフト長さ
sx         = 50;     // シャフト間隔の半分 (中心間100mm)
W          = 72;     // 部品の半幅 (X方向)
drill_y    = 85;     // シャフト面からドリル軸までの距離

crank_r    = 55;     // レバー支点→リンク接続点
lever_len  = 230;    // レバー全長(支点→握り先端)
link_len   = 140;    // リンク穴ピッチ
pin_y      = 26;     // キャリッジ側リンクピン Y
pivot_y    = pin_y - crank_r;   // レバー支点 Y (=-29)
pin_z      = 60;     // キャリッジ底からリンクピン高さ

base_t     = 15;     // ベース板厚
sock_z0    = 10;     // ベースのシャフト穴底
boss_h     = 65;     // ベースのシャフトボス高さ
carr_h     = 80;     // キャリッジ高さ
ring_h     = 40;     // ドリル固定リング高さ
head_h     = 55;     // ヘッド高さ
head_sock  = 45;     // ヘッドのシャフト穴深さ
pivot_z    = 25;     // ヘッド底から支点高さ

lever_angle = 0;     // assembly表示用 (+45 上 ～ -45 下)

$fn = 72;
e = 0.01;

/* ---------- 共通 ---------- */
module hex(af, h) { cylinder(d = af / cos(30), h = h, $fn = 6); }

// X方向の M5 締付けボルト (外側座ぐり + 内側ナット)
// side=+1: 右側 (外側面 X=+W, 内側面 X=+28)
module clamp_bolt_x(side, y, z) {
    mirror([side < 0 ? 1 : 0, 0, 0]) {
        translate([27, y, z]) rotate([0, 90, 0]) cylinder(d = 5.5, h = W - 27 + 1, $fn = 32);
        translate([W - 4, y, z]) rotate([0, 90, 0]) cylinder(d = 9.6, h = 10, $fn = 32);
        translate([27, y, z]) rotate([0, 90, 0]) rotate([0, 0, 30]) hex(8.2, 5.5);
    }
}
module rcube(s, r = 4) {
    hull() for (x = [r, s[0] - r], y = [r, s[1] - r]) translate([x, y, 0]) cylinder(r = r, h = s[2]);
}

/* =================== ベース =================== */
module base() {
    difference() {
        union() {
            translate([-110, -28, 0]) rcube([220, 240, base_t], 8);
            translate([-W, -28, 0]) rcube([2 * W, 56, boss_h], 4);
            // 補強リブ
            for (x = [-67, -45, 45, 67])
                translate([x - 4, 0, 0]) rotate([90, 0, 90])
                    linear_extrude(8) polygon([[27, base_t - e], [27, boss_h], [72, base_t - e]]);
        }
        // シャフト穴 + 端面タップ用ボルト穴(M6)
        for (s = [-1, 1]) {
            translate([s * sx, 0, sock_z0]) cylinder(d = shaft_d + shaft_clr, h = 100);
            translate([s * sx, 0, -1]) cylinder(d = 6.6, h = 20);
            translate([s * sx, 0, -1]) cylinder(d = 11.5, h = 6.5);
            translate([s * sx - 1, -30, sock_z0]) cube([2, 30, 100]);       // 割り
            for (z = [35, 55]) clamp_bolt_x(s, -21, z);
        }
        // 中央ノッチ(ナット挿入用)
        translate([-28, -29, base_t]) cube([56, 21, 100]);
        // ドリル貫通穴
        translate([0, drill_y, -1]) cylinder(d = 30, h = 30);
        // 作業台固定穴
        for (x = [-96, 96], y = [-15, 198]) {
            translate([x, y, -1]) cylinder(d = 6.6, h = 30);
            translate([x, y, base_t - 5]) cylinder(d = 12, h = 10);
        }
        // バイス/クランプ用スロット (M8 六角ボルト頭は下から)
        for (x = [-82, 82]) hull() for (y = [70, 190]) translate([x, y, 0]) {
            translate([0, 0, -1]) cylinder(d = 8.6, h = 30);
        }
        for (x = [-82, 82]) hull() for (y = [70, 190]) translate([x, y, -1]) cylinder(d = 15.5, h = 7.5);
    }
}

/* =================== キャリッジ (ドリル保持・上下動) =================== */
ring_or = (collar_d + collar_clr) / 2 + 14;
module carriage() {
    difference() {
        union() {
            translate([-W, -28, 0]) rcube([2 * W, 68, carr_h], 4);
            // アーム
            hull() {
                translate([-36, 30, 0]) cube([72, 10, carr_h]);
                translate([-30, drill_y - ring_or + 2, 0]) cube([60, 6, ring_h]);
            }
            // リング
            translate([0, drill_y, 0]) cylinder(r = ring_or, h = ring_h);
            // 締付け耳
            translate([-15, drill_y + ring_or - 14, 0]) cube([30, 28, ring_h]);
            // ばね掛け
            for (x = [-20, 20]) translate([x, 0, carr_h - e]) difference() {
                hull() { translate([-6, -3, 0]) cube([12, 6, 4]); translate([0, 3, 9]) rotate([90, 0, 0]) cylinder(d = 12, h = 6); }
                translate([0, 4, 9]) rotate([90, 0, 0]) cylinder(d = 4.5, h = 8, $fn = 24);
            }
        }
        // ドリル首穴
        translate([0, drill_y, -1]) cylinder(d = collar_d + collar_clr, h = 200);
        // ドリル本体の逃げ
        translate([0, drill_y, ring_h + 2]) cylinder(r = 38, h = 200);
        // リング割り + M6締付け x2
        translate([-1.5, drill_y, -1]) cube([3, 60, ring_h + 2]);
        for (z = [11, 29]) {
            translate([-20, drill_y + ring_or, z]) rotate([0, 90, 0]) cylinder(d = 6.6, h = 40, $fn = 32);
            translate([10, drill_y + ring_or, z]) rotate([0, 90, 0]) cylinder(d = 11.5, h = 10, $fn = 32);
            translate([-16, drill_y + ring_or, z]) rotate([0, 90, 0]) rotate([0, 0, 30]) hex(10.2, 6.5);
        }
        // LMベアリング穴 + 割り + 締付け
        for (s = [-1, 1]) {
            translate([s * sx, 0, -1]) cylinder(d = lm_od + lm_clr, h = carr_h + 2);
            translate([s * sx - 1, -30, -1]) cube([2, 30, carr_h + 2]);
            for (z = [18, 62]) clamp_bolt_x(s, -21, z);
            // リンクピン M8 (左右どちらでもレバーを付けられる)
            mirror([s < 0 ? 1 : 0, 0, 0]) {
                translate([34, pin_y, pin_z]) rotate([0, 90, 0]) cylinder(d = 8.5, h = 50, $fn = 32);
                translate([44, pin_y - 6.7, pin_z - 7.7]) cube([7, 13.4, 40]);   // ナット落とし込み
            }
        }
        translate([-28, -29, -1]) cube([56, 21, carr_h + 2]);
    }
}

/* =================== ヘッド (シャフト上端 + レバー支点) =================== */
module head() {
    difference() {
        union() {
            translate([-W, -28, 0]) rcube([2 * W, 56, head_h], 4);
            for (s = [-1, 1]) mirror([s < 0 ? 1 : 0, 0, 0])
                hull() {
                    translate([54, -20, 0]) cube([18, 1, head_h]);
                    translate([54, pivot_y, pivot_z]) rotate([0, 90, 0]) cylinder(r = 17, h = 18);
                    translate([54, -45, 0]) cube([18, 1, 8]);
                }
        }
        for (s = [-1, 1]) {
            translate([s * sx, 0, -1]) cylinder(d = shaft_d + shaft_clr, h = head_sock + 1);
            translate([s * sx, 0, -1]) cylinder(d = 6.6, h = 100);
            translate([s * sx, 0, head_h - 6]) cylinder(d = 11.5, h = 10);
            translate([s * sx - 1, -30, -1]) cube([2, 30, head_sock + 1]);
            for (z = [11, 40]) clamp_bolt_x(s, -21, z);
            // 支点 M8
            mirror([s < 0 ? 1 : 0, 0, 0]) {
                translate([20, pivot_y, pivot_z]) rotate([0, 90, 0]) cylinder(d = 8.5, h = 60, $fn = 32);
                translate([20, pivot_y, pivot_z]) rotate([0, 90, 0]) cylinder(d = 15, h = 34);
            }
            // ばね通し穴 + ピン溝
            translate([s * 20, 0, -1]) cylinder(d = 8, h = 100, $fn = 32);
            translate([s * 20 - 1.7, -9, head_h - 3.5]) cube([3.4, 18, 10]);
        }
        translate([-28, -29, -1]) cube([56, 21, head_h + 2]);
    }
}

/* =================== レバー =================== */
lever_t = 14;
module lever() {
    difference() {
        linear_extrude(lever_t) union() {
            hull() { circle(d = 32); translate([crank_r, 0]) circle(d = 28); }
            hull() { translate([crank_r, 0]) circle(d = 28); translate([lever_len - 13, 0]) circle(d = 24); }
        }
        translate([0, 0, -1]) cylinder(d = 8.5, h = 30, $fn = 32);
        translate([crank_r, 0, -1]) cylinder(d = 8.5, h = 30, $fn = 32);
        translate([crank_r, 0, -e]) hex(13.3, 7);          // M8ナット埋め込み(内側面)
        // 握り部の滑り止め溝
        for (i = [0 : 6]) translate([lever_len - 30 - i * 10, -20, lever_t - 1]) cube([2, 40, 2]);
    }
}

/* =================== リンク =================== */
link_t = 10;
module link() {
    difference() {
        hull() { cylinder(d = 22, h = link_t); translate([link_len, 0, 0]) cylinder(d = 22, h = link_t); }
        for (x = [0, link_len]) translate([x, 0, -1]) cylinder(d = 8.5, h = 20, $fn = 32);
    }
}

/* =================== スペーサー (キャリッジ⇔リンク) =================== */
module spacer() { difference() { cylinder(d = 16, h = 16); translate([0, 0, -1]) cylinder(d = 8.6, h = 20, $fn = 32); } }

/* =================== 印刷ストッパーカラー (深さ止め/上限止め) =================== */
module collar() {
    difference() {
        union() { cylinder(d = 36, h = 14); translate([8, -9, 0]) cube([22, 18, 14]); }
        translate([0, 0, -1]) cylinder(d = shaft_d + shaft_clr, h = 20);
        translate([0, -1, -1]) cube([40, 2, 20]);
        translate([23, -12, 7]) rotate([-90, 0, 0]) cylinder(d = 5.5, h = 30, $fn = 32);
        translate([23, 6, 7]) rotate([-90, 0, 0]) cylinder(d = 9.6, h = 10, $fn = 32);
        translate([23, -12, 7]) rotate([-90, 0, 0]) rotate([0, 0, 30]) hex(8.2, 5.2);
    }
}

/* =================== 組立図 =================== */
module assembly() {
    head_z0 = sock_z0 + shaft_len - head_sock;
    pz  = head_z0 + pivot_z;
    cy  = pivot_y + crank_r * cos(lever_angle);
    cz  = pz + crank_r * sin(lever_angle);
    lz  = cz - sqrt(link_len * link_len - pow(cy - pin_y, 2));   // キャリッジピン Z
    cb  = lz - pin_z;                                             // キャリッジ底 Z
    la  = atan2(cz - lz, cy - pin_y);

    color("SteelBlue") base();
    color("Silver") for (s = [-1, 1]) translate([s * sx, 0, sock_z0]) cylinder(d = shaft_d, h = shaft_len);
    color("SteelBlue") translate([0, 0, head_z0]) head();
    color("Orange") translate([0, 0, cb]) carriage();
    color("Gold") for (s = [-1, 1]) translate([s * sx, 0, cb - 16]) collar();
    // レバー (右側) X 74..88, リンク X 90..100
    color("Tomato") translate([W + 2, pivot_y, pz]) rotate([lever_angle, 0, 0]) to_yz() lever();
    color("Khaki")  translate([W + 18, pin_y, lz]) rotate([la, 0, 0]) to_yz() link();
    color("Gray") translate([W + 2, pin_y, lz]) rotate([0, 90, 0]) spacer();
    // ドリル(参考形状)
    color([0.3, 0.3, 0.3, 0.5]) translate([0, drill_y, cb]) {
        cylinder(d = collar_d, h = 40);
        translate([0, 0, 40]) cylinder(d = 65, h = 170);
        translate([0, 0, -85]) cylinder(d = 38, h = 85);
        translate([0, 0, -165]) cylinder(d = 6, h = 80);
    }
}
// 部品ローカル(x,y,z) -> 全体(z,x,y)  : XY平面の部品をYZ平面へ
module to_yz() multmatrix([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]]) children();

if (part == "assembly") assembly();
else if (part == "base") base();
else if (part == "carriage") carriage();
else if (part == "head") head();
else if (part == "lever") lever();
else if (part == "link") link();
else if (part == "spacer") spacer();
else if (part == "collar") collar();
