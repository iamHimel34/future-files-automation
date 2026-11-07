import React, {Suspense} from 'react';
import {
  AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame,
} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {Edges, PerspectiveCamera, useTexture} from '@react-three/drei';
import {SRGBColorSpace} from 'three';

type SceneData = {
  caption: string; narration: string; audio: string; durationInFrames: number;
  location: string; mood: string; action: string;
};
type StoryData = {title: string; hook: string; totalFrames: number; scenes: SceneData[]};
type Vec3 = [number, number, number];

const palettes = [
  {sky:'#18283d',ground:'#243c50',building:'#b7a28a',shadow:'#172333',accent:'#ffd36b',light:'#fff0c2'},
  {sky:'#d58c68',ground:'#94634f',building:'#e8c9a1',shadow:'#51404a',accent:'#ffe08a',light:'#fff4d5'},
  {sky:'#17243a',ground:'#34445c',building:'#a9b2bb',shadow:'#1b2738',accent:'#f5c66c',light:'#fff0c2'},
  {sky:'#a9c3c8',ground:'#667f7e',building:'#e1c7a5',shadow:'#344451',accent:'#ffcb70',light:'#fff4d5'},
  {sky:'#55476c',ground:'#45425e',building:'#c7a98d',shadow:'#29263e',accent:'#ffce77',light:'#fff0c2'},
  {sky:'#172a35',ground:'#294b4b',building:'#a9b89b',shadow:'#1c3038',accent:'#e9d17c',light:'#fff1c8'},
];

const shots: {position:Vec3; target:Vec3; fov:number}[] = [
  {position:[0,1.5,8],target:[0,0.3,-0.5],fov:39},
  {position:[-2.2,1.15,4.8],target:[-0.6,0.35,-0.4],fov:43},
  {position:[2.6,2.05,5.6],target:[0.8,0.6,-1],fov:42},
  {position:[0,3.7,6.8],target:[0,0,-0.7],fov:47},
  {position:[-3.1,0.7,4.5],target:[-0.8,0.2,-0.2],fov:45},
  {position:[0.15,1.15,3.6],target:[0,0.3,-0.7],fov:52},
];

function phraseAt(narration: string, frame: number, duration: number) {
  const words = narration.trim().split(/\s+/).filter(Boolean);
  const chunks: string[][] = [];
  for (let i=0;i<words.length;) {
    const size = chunks.length % 2 === 0 ? 3 : 4;
    chunks.push(words.slice(i,i+size));
    i += size;
  }
  const weights = chunks.map(chunk => chunk.join(' ').length + 4);
  const total = weights.reduce((a,b)=>a+b,0);
  let cursor = 0;
  for (let i=0;i<chunks.length;i++) {
    const span = duration * 0.90 * weights[i] / total;
    if (frame >= cursor && frame < cursor + span) {
      const local = frame - cursor;
      const wordWeights = chunks[i].map(word => Math.max(3, word.length));
      const wordTotal = wordWeights.reduce((a,b)=>a+b,0);
      let wordCursor = 0;
      let activeWord = chunks[i].length - 1;
      for (let w=0;w<wordWeights.length;w++) {
        const wordSpan = span * wordWeights[w] / wordTotal;
        if (local >= wordCursor && local < wordCursor + wordSpan) { activeWord = w; break; }
        wordCursor += wordSpan;
      }
      return {words:chunks[i], progress:local/span, index:i, activeWord};
    }
    cursor += span;
  }
  const last = chunks[chunks.length-1] || words;
  return {words:last, progress:1, index:chunks.length-1, activeWord:last.length-1};
}

const Box: React.FC<{size:Vec3;position:Vec3;color:string;rotation?:Vec3}> = ({size,position,color,rotation=[0,0,0]}) => (
  <mesh position={position} rotation={rotation} castShadow receiveShadow>
    <boxGeometry args={size}/>
    <meshStandardMaterial color={color} roughness={0.88}/>
    <Edges color="#1c2029" threshold={12}/>
  </mesh>
);

const Character: React.FC<{frame:number;scene:SceneData}> = ({frame,scene}) => {
  const texture = useTexture(staticFile('character.svg'));
  texture.colorSpace = SRGBColorSpace;
  const action = scene.action.toLowerCase();
  const walking = /walk|run|approach|climb|follow|move|enter|leave|cross/.test(action);
  const reacting = /startle|shock|surprise|discover|notice|turn|look/.test(action);
  const progress = Math.min(1,frame/Math.max(1,scene.durationInFrames));
  const x = -1.25 + (walking ? progress*1.35 : Math.sin(frame/22)*0.035);
  const bob = Math.abs(Math.sin(frame/(walking?4.2:12))) * (walking?0.12:0.035);
  const turn = reacting ? Math.sin(frame/5)*0.13 : Math.sin(frame/25)*0.025;
  const lean = /reach|open|pick|unfold|read|study|tilt|hold/.test(action) ? -0.09 : 0;
  const scale = 1 + (reacting ? Math.max(0,Math.sin(frame/7))*0.045 : 0);
  return (
    <mesh position={[x,-0.12+bob,0.35]} rotation={[lean,turn,0]} scale={scale}>
      <planeGeometry args={[1.55,2.35]}/>
      <meshBasicMaterial map={texture} transparent toneMapped={false}/>
    </mesh>
  );
};

const World: React.FC<{scene:SceneData;index:number;frame:number}> = ({scene,index,frame}) => {
  const p = palettes[index % palettes.length];
  const location = scene.location.toLowerCase();
  const action = scene.action.toLowerCase();
  const isCoast = /lighthouse|coast|sea|shore|beach|ocean|harbor/.test(location);
  const isTower = /tower|lighthouse|clock/.test(location+' '+action);
  const isForest = /forest|woods|garden|park|tree/.test(location);
  const isShip = /ship|boat|deck|vessel/.test(location);
  const isRoom = /attic|room|kitchen|house|study|bedroom|hall|inside/.test(location);
  const isMarket = /market|street|square|town|village/.test(location);
  const shot = shots[Math.floor(frame/42) % shots.length];
  const lightPulse = 0.3 + (Math.sin(frame/7)+1)*0.28;
  const seaShift = Math.sin(frame/18)*0.13;
  return (
    <>
      <color attach="background" args={[p.sky]}/>
      <fog attach="fog" args={[p.sky,8,23]}/>
      <PerspectiveCamera makeDefault position={shot.position} fov={shot.fov} onUpdate={camera=>camera.lookAt(...shot.target)}/>
      <ambientLight intensity={0.72}/>
      <directionalLight position={[-4,8,5]} intensity={2.1} castShadow shadow-mapSize-width={1536} shadow-mapSize-height={1536}/>
      <pointLight position={[2.5,2.8,-1.4]} color={p.accent} intensity={isTower?lightPulse*2:0.55} distance={9}/>
      <group>
        <mesh rotation={[-Math.PI/2,0,0]} position={[0,-1.28,0]} receiveShadow>
          <planeGeometry args={[32,32]}/>
          <meshStandardMaterial color={p.ground} roughness={1}/>
        </mesh>

        {isCoast && <>
          <mesh position={[0,-0.78,-5.8]} rotation={[-Math.PI/2,0,0]}>
            <planeGeometry args={[25,9]}/>
            <meshStandardMaterial color="#274b63" roughness={0.42}/>
          </mesh>
          {[0,1,2,3,4].map(n=><Box key={n} size={[2.2,0.035,0.06]} position={[-4+n*2+seaShift,-0.75+(n%2)*0.16,-5.55]} color="#8ab9c1"/>)}
          {[-3.8,3.6].map((x,n)=><mesh key={n} position={[x,-0.55,-3.9]} rotation={[0,0,n?0.22:-0.2]}><dodecahedronGeometry args={[0.85,0]}/><meshStandardMaterial color="#46545b" roughness={1}/></mesh>)}
        </>}

        {isTower && <>
          <mesh position={[1.85,0.15,-2.1]} castShadow>
            <cylinderGeometry args={[0.48,0.72,4.15,8]}/>
            <meshStandardMaterial color={p.building} roughness={0.9}/>
            <Edges color="#292735"/>
          </mesh>
          <mesh position={[1.85,2.28,-2.1]}>
            <cylinderGeometry args={[0.62,0.56,0.34,8]}/>
            <meshStandardMaterial color="#383344"/>
            <Edges color="#171824"/>
          </mesh>
          <mesh position={[1.85,2.72,-2.1]}>
            <cylinderGeometry args={[0.42,0.42,0.62,8]}/>
            <meshStandardMaterial color={p.accent} emissive={p.accent} emissiveIntensity={lightPulse}/>
            <Edges color="#fff0c2"/>
          </mesh>
          <mesh position={[1.85,3.1,-2.1]}>
            <coneGeometry args={[0.52,0.42,8]}/>
            <meshStandardMaterial color="#384052"/>
          </mesh>
          {[-0.65,0.35,1.35].map(y=><Box key={y} size={[0.13,0.28,0.04]} position={[1.85,y,-1.59]} color="#29374a"/>)}
        </>}

        {isForest && [-3,-1.7,2.1,3.4].map((x,n)=><group key={n} position={[x,-0.1,-2.5-(n%2)*1.3]}>
          <mesh position={[0,0.65,0]}><cylinderGeometry args={[0.12,0.18,1.5,7]}/><meshStandardMaterial color="#58483e"/></mesh>
          <mesh position={[0,1.65,0]}><coneGeometry args={[0.85,2.0,7]}/><meshStandardMaterial color={n%2?'#456b59':'#55765e'} roughness={1}/><Edges color="#293c3a"/></mesh>
        </group>)}

        {isShip && <>
          <Box size={[4.8,0.7,1.5]} position={[0,-0.45,-2.1]} color="#65483f" rotation={[0,0,0.02]}/>
          <Box size={[0.16,3.5,0.16]} position={[0.1,1.5,-2.2]} color="#443b39"/>
          <mesh position={[0.1,1.6,-2.1]}><planeGeometry args={[2.4,2.1]}/><meshStandardMaterial color="#d7d0bd" side={2}/></mesh>
          <Box size={[0.12,2.2,0.12]} position={[-1.15,0.65,-2.1]} color="#443b39"/>
        </>}

        {isRoom && <>
          <Box size={[7,0.18,0.18]} position={[0,2.65,-2.8]} color="#695348"/>
          <Box size={[0.18,4,0.18]} position={[-3.2,0.55,-2.8]} color="#695348"/>
          <Box size={[0.18,4,0.18]} position={[3.2,0.55,-2.8]} color="#695348"/>
          <Box size={[1.0,1.2,0.9]} position={[2.2,-0.62,-0.9]} color="#80624b"/>
          <Box size={[1.1,0.08,0.95]} position={[2.2,0.02,-0.9]} color="#b08a5e"/>
        </>}

        {isMarket && [-2.8,-1.7,2.2,3.2].map((x,n)=><group key={n} position={[x,0,-2.8]}>
          <Box size={[1.1,2.6,0.9]} position={[0,0.05,0]} color={n%2?'#a66e5b':'#d0ad82'}/>
          <Box size={[1.25,0.14,1.05]} position={[0,1.38,0]} color={p.accent}/>
          <Box size={[0.28,0.5,0.06]} position={[0,-0.8,0.49]} color="#34404d"/>
        </group>)}

        {!isTower && !isShip && !isRoom && !isMarket && !isForest && <Box size={[3.2,2.8,1]} position={[1.5,0.05,-2.6]} color={p.building}/>}
        {isTower && <Box size={[1.2,0.9,0.7]} position={[-2.4,-0.72,-1.1]} color="#62574f"/>}
        {(/mirror/.test(action+' '+location)) && <Box size={[0.1,1.45,0.9]} position={[2.45,0.45,-0.65]} color="#8bc5d0" rotation={[0,0.08,0]}/>}
        {(/door|gate|entrance/.test(action+' '+location)) && <Box size={[0.85,1.65,0.12]} position={[2.2,-0.35,-0.7]} color="#493c3b"/>}
        <Suspense fallback={null}><Character frame={frame} scene={scene}/></Suspense>
      </group>
    </>
  );
};

const Subtitle: React.FC<{scene:SceneData;frame:number}> = ({scene,frame}) => {
  const phrase = phraseAt(scene.narration,frame,scene.durationInFrames);
  const words = phrase.words;
  const enter = interpolate(phrase.progress,[0,0.16],[26,0],{extrapolateRight:'clamp'});
  const scale = interpolate(phrase.progress,[0,0.18],[0.94,1],{extrapolateRight:'clamp'});
  return (
    <AbsoluteFill style={{justifyContent:'flex-end',alignItems:'center',padding:'0 66px 205px',pointerEvents:'none'}}>
      <div style={{maxWidth:950,minHeight:118,display:'flex',alignItems:'center',justifyContent:'center',flexWrap:'wrap',gap:'8px 15px',padding:'22px 30px',borderRadius:22,background:'rgba(8,13,24,.88)',border:'2px solid rgba(255,255,255,.82)',boxShadow:'0 12px 34px rgba(0,0,0,.42)',transform:`translateY(${enter}px) scale(${scale})`}}>
        {words.map((word,i)=><span key={i} style={{fontFamily:'Arial Black,Arial,sans-serif',fontSize:60,fontWeight:1000,lineHeight:1.12,letterSpacing:-1.7,color:i===phrase.activeWord?'#101827':'#ffffff',background:i===phrase.activeWord?'#ffd86b':'transparent',padding:i===phrase.activeWord?'2px 8px':'2px 0',borderRadius:8,textShadow:i===phrase.activeWord?'none':'0 4px 0 #101827, 0 7px 18px rgba(0,0,0,.8)',textTransform:'uppercase',transform:i===phrase.activeWord?'translateY(-5px) scale(1.06)':'none'}}>{word}</span>)}
      </div>
    </AbsoluteFill>
  );
};

const SceneLayer: React.FC<{scene:SceneData;index:number}> = ({scene,index}) => {
  const frame = useCurrentFrame();
  const duration = scene.durationInFrames;
  const opacity = interpolate(frame,[0,8,duration-8,duration],[0,1,1,0],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const titleY = interpolate(frame,[0,16],[65,0],{extrapolateRight:'clamp'});
  const shotNumber = Math.floor(frame/36)%shots.length;
  const cutFlash = frame % 36 < 3 ? 0.18 : 0;
  const scenePulse = 1 + Math.sin(frame/19)*0.008;
  return (
    <AbsoluteFill style={{opacity,backgroundColor:'#172033',transform:`scale(${scenePulse})`}}>
      <ThreeCanvas width={1080} height={1920} camera={{position:[0,1.5,8],fov:39}} style={{position:'absolute',inset:0}}>
        <World scene={scene} index={index} frame={frame}/>
      </ThreeCanvas>
      <AbsoluteFill style={{pointerEvents:'none'}}>
        <div style={{position:'absolute',top:118,left:58,right:58,display:'flex',justifyContent:'space-between',alignItems:'center'}}>
          <div style={{padding:'13px 19px',borderRadius:12,background:'rgba(7,13,25,.82)',border:'1px solid rgba(255,255,255,.35)',fontFamily:'Arial Black,Arial,sans-serif',fontSize:27,fontWeight:900,letterSpacing:2,color:'#fff',transform:`translateY(${titleY}px)`}}>{scene.caption}</div>
          <div style={{fontFamily:'Arial,sans-serif',fontSize:23,fontWeight:800,letterSpacing:3,color:'#fff',textShadow:'0 2px 8px #111'}}>0{index+1} / 06</div>
        </div>
        <Subtitle scene={scene} frame={frame}/>
        <div style={{position:'absolute',inset:0,background:'#ffffff',opacity:cutFlash,pointerEvents:'none'}}/>
        <div style={{position:'absolute',top:0,left:0,height:9,width:`${(frame/duration)*100}%`,background:'linear-gradient(90deg,#ffb84d,#fff09a)',boxShadow:'0 0 20px #ffd36b'}}/>
        <div style={{position:'absolute',top:155,left:60,fontFamily:'Arial,sans-serif',fontSize:19,fontWeight:800,letterSpacing:4,color:'rgba(255,255,255,.68)'}}>SHOT {String(shotNumber+1).padStart(2,'0')}</div>
      </AbsoluteFill>
      <Audio src={staticFile("generated/scene-transition.mp3")} volume={0.12}/>
      <Audio src={staticFile(scene.audio)}/>
    </AbsoluteFill>
  );
};

export const Short: React.FC<{story:StoryData}> = ({story}) => {
  let cursor = 0;
  return (
    <AbsoluteFill style={{backgroundColor:'#172033'}}>
      <Audio src={staticFile('generated/ambience.mp3')} volume={0.12}/>
      {story.scenes.map((scene,index)=>{
        const start=cursor;
        cursor+=scene.durationInFrames-(index<story.scenes.length-1?8:0);
        return <Sequence key={index} from={start} durationInFrames={scene.durationInFrames}>
          <SceneLayer scene={scene} index={index}/>
        </Sequence>;
      })}
      <AbsoluteFill style={{pointerEvents:'none',justifyContent:'flex-end',alignItems:'center',paddingBottom:48}}>
        <div style={{fontFamily:'Arial Black,Arial,sans-serif',fontWeight:900,fontSize:25,letterSpacing:5,color:'rgba(255,255,255,.72)',textShadow:'0 2px 10px #111'}}>FUTURE FILES</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
