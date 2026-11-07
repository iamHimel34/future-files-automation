import React from 'react';
import {Composition} from 'remotion';
import {Short} from './Short';
import story from '../public/generated/story.json';

export const Root: React.FC = () => {
  const duration = Math.max(1, story.totalFrames || 1800);
  return (
    <Composition
      id="FutureFilesShort"
      component={Short}
      durationInFrames={duration}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{story}}
    />
  );
};
