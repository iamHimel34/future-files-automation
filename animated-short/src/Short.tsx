import React from 'react';
import {
  AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame,
} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {Edges} from '@react-three/drei';
import type {Mesh} from 'three';

type SceneData = {
  caption: string;
  narration: string;
  audio: string;
  durationInFrames: number;
  location: string;
  mood: string;
  action: string;
};
type StoryData = {title: string; hook: string; totalFrames: number; scenes: SceneData[]};

const palettes = [
  {sky:'#f3a96f', ground:'#b86e50', building:'#e8c39a', shadow:'#33435b', accent:'#e9d16c'},
  {sky:'#8bb9c7', ground:'#6d8f91', building:'#d8c9a8', shadow:'#273c54', accent:'#f0b66b'},
  {sky:'#b49ac8', ground:'#716b8e', building:'#e1c5b0', shadow:'#302d4a', accent:'#f1c66b'},
  {sky:'#e6a28a', ground:'#9b7166', building:'#eed6a8', shadow:'#38485c', accent:'#d7e0a1'},
  {sky:'#8bb6a4', ground:'#5c8277', building:'#d9c99e', shadow:'#304657', accent:'#f2c76d'},
  {sky:'#7785a8', ground:'#46536f', building:'#c9b8a0', shadow:'#252c46', accent:'#f4c46c'},
];

const OutlineBox: React.FC<{size:[number,number,number]; position:[number,number,number]; color:string}> = ({size,position,color}) => (
  <mesh position={position} castShadow receiveShadow>
    <boxGeometry args={size}/>
    <meshStandardMaterial color={color} roughness={0.92}/>
    <Edges color="#201d2a" threshold={12}/>
  </mesh>
);

const Character: React.FC<{frame:number; accent:string}> = ({frame,accent}) => {
  const bob = Math.sin(frame / 12) * 0.08;
  const turn = Math.sin(frame / 42) * 0.12;
  return (
    <group position={[-0.85, -0.1 + bob, 0.35]} rotation={[0,turn,0]}>
      <mesh position={[0,-0.42,0]} castShadow>
        <capsuleGeometry args={[0.23,0.62,5,10]}/>
        <meshStandardMaterial color="#e8b44f" roughness={0.9}/>
        <Edges color="#171824" threshold={10}/>
      </mesh>
      <mesh position={[0,0.35,0.02]} castShadow>
        <sphereGeometry args={[0.32,18,14]}/>
        <meshStandardMaterial color="#f2c69c" roughness={0.95}/>
        <Edges color="#171824" threshold={10}/>
      </mesh>
      <mesh position={[-0.1,0.4,0.29]}>
        <sphereGeometry args={[0.035,8,8]}/>
        <meshBasicMaterial color="#171824"/>
      </mesh>
      <mesh position={[0.1,0.4,0.29]}>
        <sphereGeometry args={[0.035,8,8]}/>
        <meshBasicMaterial color="#171824"/>
      </mesh>
      <mesh position={[0,0.68,0]}>
        <sphereGeometry args={[0.34,14,8,0,Math.PI*2,0,Math.PI/2]}/>
        <meshStandardMaterial color={accent} roughness={1}/>
        <Edges color="#171824" threshold={10}/>
      </mesh>
      <mesh position={[-0.27,-0.22,0]} rotation={[0,0,-0.35]}>
        <capsuleGeometry args={[0.07,0.36,4,8]}/>
        <meshStandardMaterial color="#e8b44f"/>
        <Edges color="#171824"/>
      </mesh>
      <mesh position={[0.27,-0.22,0]} rotation={[0,0,0.35]}>
        <capsuleGeometry args={[0.07,0.36,4,8]}/>
        <meshStandardMaterial color="#e8b44f"/>
        <Edges color="#171824"/>
      </mesh>
    </group>
  );
};

const World: React.FC<{scene:SceneData; index:number; frame:number}> = ({scene,index,frame}) => {
  const p = palettes[index % palettes.length];
  const drift = Math.sin(frame / 90) * 0.18;
  const isTower = /tower|clock/i.test(scene.location + scene.action);
  const isMarket = /market|street|square/i.test(scene.location);
  return (
    <>
      <color attach="background" args={[p.sky]}/>
      <fog attach="fog" args={[p.sky, 8, 22]}/>
      <ambientLight intensity={0.78}/>
      <directionalLight position={[-4,7,5]} intensity={2.2} castShadow shadow-mapSize-width={1024} shadow-mapSize-height={1024}/>
      <group position={[drift,0,0]}>
        <mesh rotation={[-Math.PI/2,0,0]} position={[0,-1.25,0]} receiveShadow>
          <planeGeometry args={[30,30]}/>
          <meshStandardMaterial color={p.ground} roughness={1}/>
        </mesh>
        <OutlineBox size={[2.7,3.2,1.2]} position={[1.4,0.35,-1.5]} color={p.building}/>
        <OutlineBox size={[0.58,0.78,0.08]} position={[0.9,0.45,-0.86]} color={p.shadow}/>
        <OutlineBox size={[0.58,0.78,0.08]} position={[1.9,0.45,-0.86]} color={p.shadow}/>
        <OutlineBox size={[0.12,1.4,0.12]} position={[2.75,-0.25,-0.8]} color={p.shadow}/>
        <mesh position={[2.75,0.55,-0.8]}>
          <sphereGeometry args={[0.17,12,10]}/>
          <meshStandardMaterial color={p.accent} emissive={p.accent} emissiveIntensity={0.25}/>
          <Edges color="#201d2a"/>
        </mesh>
        <group position={[-2.25,-0.05,-1.2]}>
          <mesh position={[0,0.5,0]} castShadow>
            <cylinderGeometry args={[0.08,0.11,1.1,8]}/>
            <meshStandardMaterial color="#594d46"/>
            <Edges color="#201d2a"/>
          </mesh>
          <mesh position={[0,1.25,0]} castShadow>
            <sphereGeometry args={[0.62,12,10]}/>
            <meshStandardMaterial color="#587b63" roughness={1}/>
            <Edges color="#201d2a"/>
          </mesh>
        </group>
        {isTower && <OutlineBox size={[1.25,4.5,1.25]} position={[0.8,1.0,-2.5]} color={p.building}/>}
        {isMarket && [0,1,2].map((n)=><OutlineBox key={n} size={[0.75,0.9,0.55]} position={[-2.8+n*0.75,-0.7,0.1]} color={n%2?p.accent:'#c87e62'}/>)}
        <Character frame={frame} accent={p.shadow}/>
      </group>
    </>
  );
};

const SceneLayer: React.FC<{scene:SceneData; index:number; start:number; duration:number}> = ({scene,index,start,duration}) => {
  const frame = useCurrentFrame();
  const local = frame - start;
  const opacity = interpolate(local,[0,12,duration-12,duration],[0,1,1,0],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const captionY = interpolate(local,[0,18],[48,0],{extrapolateRight:'clamp'});
  return (
    <AbsoluteFill style={{opacity}}>
      <ThreeCanvas width={1080} height={1920} camera={{position:[0,1.4,7.2],fov:38}} style={{position:'absolute',inset:0}}>
        <World scene={scene} index={index} frame={local}/>
      </ThreeCanvas>
      <AbsoluteFill style={{justifyContent:'space-between',padding:'145px 76px 185px',pointerEvents:'none'}}>
        <div style={{alignSelf:'center',padding:'18px 28px',background:'rgba(27,25,39,.84)',border:'3px solid #171824',borderRadius:18,boxShadow:'8px 9px 0 rgba(23,24,36,.35)',transform:`translateY(${captionY}px)`,opacity:interpolate(local,[0,12],[0,1],{extrapolateRight:'clamp'})}}>
          <div style={{fontFamily:'Arial Black, sans-serif',fontSize:55,fontWeight:900,letterSpacing:2,color:'#fff7e7',textAlign:'center',textShadow:'3px 4px 0 #25243a'}}>{scene.caption}</div>
        </div>
        <div style={{alignSelf:'center',maxWidth:900,padding:'22px 30px',background:'rgba(20,23,37,.82)',borderRadius:18,border:'2px solid rgba(255,255,255,.55)'}}>
          <div style={{fontFamily:'Arial, sans-serif',fontSize:39,fontWeight:700,lineHeight:1.28,color:'#fff',textAlign:'center',textShadow:'0 2px 8px #111'}}>{scene.narration}</div>
        </div>
      </AbsoluteFill>
      <Audio src={staticFile(scene.audio)}/>
    </AbsoluteFill>
  );
};

export const Short: React.FC<{story:StoryData}> = ({story}) => {
  let cursor = 0;
  return (
    <AbsoluteFill style={{backgroundColor:'#202033'}}>
      {story.scenes.map((scene,index)=>{
        const start=cursor;
        cursor+=scene.durationInFrames;
        return <Sequence key={index} from={start} durationInFrames={scene.durationInFrames}>
          <SceneLayer scene={scene} index={index} start={0} duration={scene.durationInFrames}/>
        </Sequence>;
      })}
      <AbsoluteFill style={{pointerEvents:'none',justifyContent:'flex-end',alignItems:'center',paddingBottom:45}}>
        <div style={{fontFamily:'Arial,sans-serif',fontWeight:800,fontSize:24,letterSpacing:5,color:'rgba(255,255,255,.65)'}}>FUTURE FILES</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
