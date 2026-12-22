import React from 'react';
import {registerRoot,Composition} from 'remotion';
import {V6CinemaComposition,V6_DEFAULT_PROPS,V6CinemaProps} from './V6CinemaComposition';
const Cinema: React.FC<V6CinemaProps & Record<string,unknown>>=V6CinemaComposition;
const Root=()=> <Composition id="V6Cinema" component={Cinema} width={1080} height={1920} fps={30}
  durationInFrames={900} defaultProps={{...V6_DEFAULT_PROPS}}
  calculateMetadata={({props})=>({durationInFrames:props.total_frames})}/>;
registerRoot(Root);
