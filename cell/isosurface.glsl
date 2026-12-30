// Continuous occupancy of channel 2. Quadratic cardinal B-spline on voxel
// centres. Components yzw are analytical derivatives in lattice units.
vec4 field(vec3 x) {
    ivec3 center=ivec3(floor(x));
    vec3 u=fract(x)-.5;
    vec3 a=.5-u,b=.5+u;
    vec3 w[3]=vec3[3](.5*a*a,.75-u*u,.5*b*b);
    vec3 dw[3]=vec3[3](-a,-2.*u,b);
    vec4 f=vec4(0);
    for(int k=0;k<3;k++)for(int j=0;j<3;j++){
        vec2 line=vec2(0);
        for(int i=0;i<3;i++){
            line+=density(center+ivec3(i,j,k)-1,2u)*vec2(w[i].x,dw[i].x);
        }
        f+=vec4(line.xy*w[j].y*w[k].z,line.x*dw[j].y*w[k].z,line.x*w[j].y*dw[k].z);
    }
    return f;
}

// RAY
    // Same physical ray, cut plane and shadow pass as the voxel renderer.
    float lo=t;
    float stride=.45/max(abs(ray.x),max(abs(ray.y),abs(ray.z)));
    int count=int(ceil((stop-t)/stride));
    for(int sampleIndex=0;sampleIndex<=count;sampleIndex++){
        float hi=min(t+float(sampleIndex)*stride,stop);
        if(field(origin+hi*ray).x<.5){lo=hi;continue;}
        for(int j=0;j<6;j++){
            float mid=(lo+hi)*.5;
            if(field(origin+mid*ray).x>=.5)hi=mid;else lo=mid;
        }
        vec3 x=origin+hi*ray;
        vec3 surface=(x-center)*spacing();
        if(depth){pixel.x=dot(surface,key);return;}
        vec3 grad=-field(x).yzw/spacing();
        vec3 n=normalize(grad+.00001*eye);
        bool section=sampleIndex==0&&pc.grid.w<pc.grid.z&&abs(top.z-x.z)<.0001;
        if(section){
            vec3 dist=min(abs(top-x),abs(x))*spacing();
            int axis=dist.x<dist.y?0:1;
            if(dist.z<dist[axis])axis=2;
            n=vec3(0);
            n[axis]=-stepSign[axis];
        }
        vec2 uv=vec2(dot(surface,sx),-dot(surface,sy))*shadowScale+area*.5;
        float visibility=1.-.48*shadeDepth(vec3(uv,dot(surface,key)));
        float diffuse=max(0.,dot(n,key));
        float edge=pow(1.-clamp(dot(n,eye),0.,1.),2.);
        vec3 halfVec=normalize(key+eye+vec3(1.e-6));
        float spec=distribution(clamp(dot(n,halfVec),0.,1.),.47);
        vec3 material=section?vec3(.13,.65,.68):vec3(.065,.33,.89);
        vec3 col=material*(.23+visibility*diffuse)+vec3(.06,.62,.74)*edge+.12*visibility*spec;
        pixel=vec4(col,1.);
        return;
    }
}
