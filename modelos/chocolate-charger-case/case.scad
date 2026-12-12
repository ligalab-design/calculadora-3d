// Chocolate Bar Charger Case - LIGA LAB - carregador Xiaomi 67W
// PART = "body" | "cap" | "body_lg" | "cap_lg" | "assembly"
PART = "assembly";
TEXT = true;            // LG em relevo junto da peça (impressao 1 cor)
$fn = 48;

W = 55.5;  D = 32.6;  H = 92;   R = 4;     // externo
CW = 49.9; CD = 28.6;                       // cavidade (carregador 49.3 x 28.0 + folga)
CHG_H = 55.2;                               // altura carregador 54.7 + folga
TOP = 2;                                    // parede superior
CAP_H = 23;                                 // tampa = 1 fileira
SLEEVE = 6;  SL_W = 1.5; SL_GAP = 0.2;      // lingueta de encaixe
COLS = 3; ROWS = 4; GAP = 2.5; RELIEF = 1.2; CH = 0.8;
GW = (W - 2*GAP - (COLS-1)*GAP)/COLS;  GH = H/ROWS - GAP;
FONT = "Liberation Sans:style=Bold";

module rbox(w,d,z0,z1,r=R){
  hull() for(x=[-1,1],y=[-1,1]) translate([x*(w/2-r),y*(d/2-r),z0]) cylinder(r=r,h=z1-z0);
}
module gomo(){ // bloco com chanfro
  hull(){ translate([-GW/2,-0.01,-GH/2]) cube([GW,0.01,GH]);
          translate([-GW/2+CH,-RELIEF,-GH/2+CH]) cube([GW-2*CH,0.01,GH-2*CH]); }
}
function gx(c) = -W/2 + GAP + GW/2 + c*(GW+GAP);
function gz(r) = r*H/ROWS + H/ROWS/2;
module gomos(rows){ for(r=rows,c=[0:COLS-1]) translate([gx(c),-D/2+0.01,gz(r)]) gomo(); }
module lgs(rows){ for(r=rows,c=[0:COLS-1])
  translate([gx(c),-D/2-RELIEF+0.01,gz(r)]) rotate([90,0,0])
    linear_extrude(0.6) text("LG",size=6.5,font=FONT,halign="center",valign="center"); }
module rib(z,p){ for(s=[-1,1]) translate([s*CW/2,0,z]) rotate([90,0,0]) scale([p/0.8,1,1]) cylinder(r=0.8,h=16,center=true); }

module body(){
  difference(){
    union(){ rbox(W,D,CAP_H,H); gomos([1:ROWS-1]); }
    rbox(CW,CD,CAP_H-1,H-TOP,2);                       // cavidade
    hull() for(x=[-1,1]) translate([x*9.5,0,H-TOP-1]) cylinder(r=6.5,h=5); // saída dos pinos
    translate([0,0,CAP_H+SLEEVE/2]) rib(0,0.55);       // canal da trava
    translate([0,D/2-0.6,H-H/ROWS*1.5]) rotate([-90,0,0]) linear_extrude(1)  // LIGA LAB traseira
      mirror([1,0,0]) text("LIGA LAB",size=5,font=FONT,halign="center",valign="center");
  }
  intersection(){ rbox(CW+1,CD+1,0,H); rib(H-TOP-CHG_H-0.6,0.45); } // batente do carregador
  if(TEXT) lgs([1:ROWS-1]);
}
module cap(){
  difference(){
    union(){
      hull(){ rbox(W,D,R,CAP_H); rbox(W-2*R+2,D-2*R+2,0,R,1); }
      gomos([0]);
      rbox(CW-2*SL_GAP,CD-2*SL_GAP,CAP_H-0.01,CAP_H+SLEEVE,1.8);
      translate([0,0,CAP_H+SLEEVE/2]) rib(0,0.45);
    }
    rbox(CW-2*SL_GAP-2*SL_W,CD-2*SL_GAP-2*SL_W,2,CAP_H+SLEEVE+1,1);
    translate([0,0,CAP_H+SLEEVE/2+0.6]) cube([CW+3,4,SLEEVE],center=true); // fendas -> abas flexíveis
  }
  if(TEXT) lgs([0]);
}
if(PART=="body") body();
else if(PART=="cap") cap();
else if(PART=="body_lg") lgs([1:ROWS-1]);
else if(PART=="cap_lg") lgs([0]);
else { color("saddlebrown") body(); color("chocolate") translate([0,0,-15]) cap(); }
