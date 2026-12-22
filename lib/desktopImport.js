'use client';
// Bringing a video from the computer into a new video design, for the desktop app.
// Another program (Jace Record, the Minecraft recorder, say) runs
//   jace-design --import /path/to/video.mp4    (or a jacedesign://import?file=… link)
// The desktop app then serves just that one file at jdimport://file/<random token> and opens
// /new?import=<that address>&name=<file name>. Pages can't reach the file any other way.
import { blankPage, normalizeDesign } from './design';
import { videoEl } from './blocks';
import { uploadMedia, videoInfo } from './media';

const SCENE_MAX = 60; // a scene is at most 60 seconds (see normalizeDesign)

/** The address of a file the desktop app offers to import, from this page's address. */
export function desktopImport() {
  if (typeof location === 'undefined') return null;
  const sp = new URLSearchParams(location.search);
  const url = sp.get('import');
  if (!url || !/^jdimport:\/\/file\/[A-Za-z0-9_-]{16,64}$/.test(url)) return null;
  const name = (sp.get('name') || 'Recording.mp4').replace(/[\\/]/g, '').slice(0, 120) || 'Recording.mp4';
  return { url, name };
}

/** Reads and uploads the video, and returns { title, design }: a video design that plays the
 *  whole clip, in scenes of up to a minute. onStatus(text) says how it's going. */
export async function videoDesignFromDesktop({ url, name }, onStatus) {
  onStatus?.('Reading the video…');
  const r = await fetch(url);
  if (!r.ok) throw new Error('The desktop app could not read that video. Try importing it again.');
  const blob = await r.blob();
  const type = blob.type && blob.type.startsWith('video/') ? blob.type : 'video/mp4';
  const file = new File([blob], name, { type });
  const info = await videoInfo(file);
  const src = await uploadMedia(file, { onProgress: (p) => onStatus?.(`Uploading video… ${Math.round(p * 100)}%`) });

  // A 16:9 clip makes a 1920×1080 video; other shapes keep theirs, 1920 on the long side.
  const ratio = info.width / info.height;
  let W = 1920;
  let H = 1080;
  if (Math.abs(ratio - 16 / 9) > 0.02) {
    const s = 1920 / Math.max(info.width, info.height);
    W = Math.round((info.width * s) / 2) * 2;
    H = Math.round((info.height * s) / 2) * 2;
  }
  const length = Math.max(0.5, info.duration || 0.5);
  const scenes = Math.max(1, Math.ceil(length / SCENE_MAX));
  const pages = Array.from({ length: scenes }, (_, i) => {
    const start = i * SCENE_MAX;
    const end = Math.min(length, start + SCENE_MAX);
    return {
      ...blankPage('#000000'),
      duration: Math.max(0.5, Math.ceil((end - start) * 10) / 10),
      transition: 'none',
      elements: [videoEl({ src, poster: info.poster, duration: length, trimStart: start, trimEnd: end, x: 0, y: 0, w: W, h: H })],
    };
  });
  const asset = { id: Math.random().toString(36).slice(2, 10), kind: 'video', src, poster: info.poster, width: info.width, height: info.height, duration: Math.round(length * 10) / 10, name: name.slice(0, 80) };
  const title = name.replace(/\.[a-z0-9]+$/i, '') || 'Recording';
  return { title, design: normalizeDesign({ kind: 'video', width: W, height: H, pages, assets: [asset], fonts: [], googleFonts: [] }) };
}
