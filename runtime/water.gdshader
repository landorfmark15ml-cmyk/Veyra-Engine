shader_type spatial;
uniform vec3 sea:source_color;
varying vec2 p;
void vertex(){
 p=VERTEX.xz;
 VERTEX.y+=0.10*sin(p.x*1.6+TIME)+0.07*cos(p.y*2.5+TIME*1.4);
}
void fragment(){
 float w=sin(p.x*3.+TIME+cos(p.y*7.))+cos(p.y*5.+sin(p.x*2.+TIME*1.4));
 float f=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
 ALBEDO=mix(sea*(.9+w*.08),vec3(.14,.51,.69),f*.5);
 NORMAL=normalize(NORMAL+vec3(w*.045,0.,cos(p.y*5.+TIME)*.07));
 ROUGHNESS=.38;SPECULAR=.14;
}
