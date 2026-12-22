import React from 'react';
import {AbsoluteFill,useCurrentFrame} from 'remotion';

// Diagrammatic section, with one camera and continuous hoist coordinates.
export const MineSection:React.FC<{id:number;duration:number;title:string}>=({id,duration,title})=>{
 const f=useCurrentFrame(),t=f/(duration-1),p=t*t*(3-2*t);
 const y=id===8?650+555*p:id===9?1205-555*p:650;
 const water=id===3?1510-p*320:1190;
 const scale=[1,1.25+.25*p,1,1+.18*p,1.55-.38*p,1.3-.25*p,1+.2*p,2.35-.58*p,1.45,1.4,1.1-.15*p][id];
 const focus=id===1||id===4?1150:id===7||id===5?675:id>=8&&id<=9?y:942;
 return <AbsoluteFill style={{background:'#071822',color:'white',fontFamily:'Arial'}}>
 <svg width="1080" height="1920">
  <defs>
    <linearGradient id="metal"><stop stopColor="#364856"/><stop offset=".32" stopColor="#eef3ed"/><stop offset=".7" stopColor="#8e9e9e"/><stop offset="1" stopColor="#263844"/></linearGradient>
    <linearGradient id="sea" x2="0" y2="1"><stop stopColor="#2ec6d2"/><stop offset="1" stopColor="#023349"/></linearGradient>
    <radialGradient id="beam"><stop stopColor="#ffd15e" stopOpacity=".43"/><stop offset="1" stopColor="#ffd15e" stopOpacity="0"/></radialGradient>
  </defs>
  <g transform={`translate(540 960) scale(${scale}) translate(-540 ${-focus})`}>
   <rect x="-200" y="548" width="1480" height="1900" fill="#392f2c"/>
   {Array.from({length:52},(_,i)=><path key={i} d={`M-200 ${559+31*i} q300 ${Math.sin(i)*43} 700 0 t900 -30`} fill="none" stroke={['#77604c','#524336','#28252a','#9a6945'][i%4]} opacity=".55" strokeWidth={4+i%9}/>)}
   <path d="M-100 1580L250 1080H1210" fill="none" stroke="#071822" strokeWidth="288" strokeLinejoin="round"/>
   {Array.from({length:8},(_,i)=><path key={i} d={`M${200+i*140} 1220 l20 -255h95l20 255`} stroke="#536268" strokeWidth="13" fill="none"/>)}
   <path d={`M-100 ${water} q100 ${18*Math.sin(t*12)} 200 0 t200 0 t200 0 t200 0 t200 0 t200 0 t200 0 v480h-1500Z`} fill="url(#sea)" stroke="#6fdee5" strokeWidth="5"/>
   <path d="M-100 545H1200" stroke="#ca8d58" strokeWidth="10"/>
   <g stroke="#e8b66b" strokeWidth="12" fill="none">
    <path d="M385 540L530 276H576L710 540M444 444H660M482 360H620M386 540L620 360"/>
    <circle cx="555" cy="300" r="40"/>
   </g>
   {id>=5&&<g>
    <rect x="464" y="548" width="182" height={id===6?390*p:390} fill="#081a22" stroke="#b88957" strokeWidth="7"/>
    {id===6&&<path stroke="#ffcf57" strokeWidth="23" d={`M555 330V${540+390*p}`}/>}
   </g>}
   {id>=7&&<g>
    <path stroke="#dadede" strokeWidth="6" d={`M555 340V${y-178}`}/>
    <g transform={`translate(555 ${y})`}>
      <circle cy="-95" r="214" fill="url(#beam)"/>
      <rect x="-62" y="-184" width="124" height="184" rx="54" fill="url(#metal)" stroke="#f5cd80" strokeWidth="3"/>
      <rect x="-45" y="-143" width="90" height="88" rx="37" fill="#102433"/>
      <path d="M-62 -42H62M-62 -155H62" stroke="#e99930" strokeWidth="13"/>
      <circle cy="-107" r="20" fill="#ffbd51"/>
    </g>
   </g>}
   {Array.from({length:id>=10?0:5},(_,i)=><g key={i} transform={`translate(${i<3?287+i*65:520+i*65} 1188)`}>
    <circle cy="-103" r="81" fill="url(#beam)"/>
    <path d="M-16 0L-11 -56Q0 -76 11 -56L16 0" fill="#294455" stroke="#96a9ac" strokeWidth="6"/>
    <circle cy="-83" r="17" fill="#b78661"/><path d="M-22 -87Q-17 -125 21 -87Z" fill="#ffb441"/>
    <circle cx="13" cy="-96" r="5" fill="#fff"/>
   </g>)}
  </g>
 </svg>
 <AbsoluteFill style={{background:'linear-gradient(#071822 3%,transparent 36%,transparent 66%,#071822 94%)'}}/>
 <div style={{position:'absolute',left:70,top:203,right:58}}>
   <div style={{fontSize:26,letterSpacing:5,color:'#ffca69',fontWeight:700}}>ILLUSTRATION　/　{String(id).padStart(2,'0')}</div>
   <div style={{fontSize:id===10?112:82,fontWeight:900,letterSpacing:-3,lineHeight:1.04,marginTop:22}}>{title}</div>
 </div>
 </AbsoluteFill>
};
