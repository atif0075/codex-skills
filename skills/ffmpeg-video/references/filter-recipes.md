# ffmpeg filter recipes

Read this when the core commands in SKILL.md do not cover the job. Each recipe re-encodes
video unless it says otherwise; append the usual output options
(`-c:v libx264 -crf 23 -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart`) for MP4.

## Framing

```bash
# Fit 16:9 into a vertical 1080x1920 frame with black bars (no cropping)
ffmpeg -i in.mp4 -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1" out-916.mp4

# Centre-crop 16:9 to 9:16 (fills the frame, loses the sides)
ffmpeg -i in.mp4 -vf "crop=ih*9/16:ih,scale=1080:1920" out-916-crop.mp4

# Blurred background instead of black bars
ffmpeg -i in.mp4 -filter_complex "[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2" out-916-blur.mp4

# Remove black borders: detect, then crop with the suggested values
ffmpeg -ss 30 -i in.mp4 -t 10 -vf cropdetect -f null - 2>&1 | grep -o 'crop=[0-9:]*' | sort | uniq -c | sort -rn | head -1
```

## Time

```bash
# 2x speed, video and audio (atempo accepts 0.5 to 100; chain for more)
ffmpeg -i in.mp4 -filter_complex "[0:v]setpts=PTS/2[v];[0:a]atempo=2.0[a]" -map "[v]" -map "[a]" fast.mp4

# Slow motion 0.5x, video only
ffmpeg -i in.mp4 -vf "setpts=2*PTS" -an slow.mp4

# Timelapse: keep 1 frame in 30
ffmpeg -i in.mp4 -vf "select='not(mod(n,30))',setpts=N/(30*TB)" -an timelapse.mp4

# Change frame rate (drops/duplicates frames; use minterpolate only if you accept artefacts)
ffmpeg -i in.mp4 -vf "fps=30" out-30fps.mp4
```

## Joining files that differ

The concat demuxer needs identical codecs, resolution, frame rate and audio layout. When
they differ, normalise inside the concat filter:

```bash
ffmpeg -i a.mp4 -i b.mov -filter_complex \
 "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v0];
  [1:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v1];
  [0:a]aresample=48000,aformat=channel_layouts=stereo[a0];
  [1:a]aresample=48000,aformat=channel_layouts=stereo[a1];
  [v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
 -map "[v]" -map "[a]" -c:v libx264 -crf 22 -c:a aac joined.mp4
```

An input without an audio track breaks `concat` with `a=1`; give it silence with
`-f lavfi -t <duration> -i anullsrc=r=48000:cl=stereo` as an extra input.

## Overlays

```bash
# Logo watermark at 50 percent opacity, 20 px from the bottom-right corner
ffmpeg -i in.mp4 -i logo.png -filter_complex \
 "[1:v]scale=200:-1,format=rgba,colorchannelmixer=aa=0.5[wm];[0:v][wm]overlay=W-w-20:H-h-20" \
 -c:a copy out-wm.mp4

# Text (needs a build with drawtext / libfreetype; check ffmpeg -filters)
ffmpeg -i in.mp4 -vf "drawtext=fontfile=/path/Inter.ttf:text='Draft':fontsize=48:fontcolor=white@0.6:x=w-tw-30:y=30" out-text.mp4

# Picture-in-picture: webcam in the corner of a screen recording
ffmpeg -i screen.mp4 -i cam.mp4 -filter_complex "[1:v]scale=iw/4:-2[pip];[0:v][pip]overlay=W-w-30:H-h-30[v]" -map "[v]" -map '0:a?' out-pip.mp4
```

## Size targets

```bash
# Two-pass to hit a file size: bitrate_kbps = target_MB * 8192 / seconds - audio_kbps
ffmpeg -y -i in.mp4 -c:v libx264 -b:v 1800k -pass 1 -an -f null /dev/null
ffmpeg -i in.mp4 -c:v libx264 -b:v 1800k -pass 2 -c:a aac -b:a 128k out.mp4
rm -f ffmpeg2pass-*.log*
```

On Windows replace `/dev/null` with `NUL`. Use two-pass only for hard size limits; CRF is
better for everything else.

## Frames and previews

```bash
# One PNG per second
ffmpeg -i in.mp4 -vf fps=1 frames/%04d.png

# Frames at scene changes (threshold 0.3; lower catches more)
ffmpeg -i in.mp4 -vf "select='gt(scene,0.3)'" -fps_mode vfr scenes/%03d.png

# High-quality GIF via a generated palette
ffmpeg -ss 5 -t 4 -i in.mp4 -vf "fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" out.gif
```

GIFs are huge; an MP4 or WebM loop is usually 10x smaller if the destination accepts it.

## HDR to SDR

iPhone and drone footage is often HLG or PQ 10-bit. Re-encoding it to 8-bit without tone
mapping looks washed out. With a build that has `zscale` (libzimg):

```bash
ffmpeg -i hdr.mov -vf "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p" \
  -c:v libx264 -crf 20 -c:a copy sdr.mp4
```

Without `zscale`, either keep HDR (`libx265 -pix_fmt yuv420p10le -tag:v hvc1` with the
colour metadata copied) or convert on a machine with a fuller ffmpeg build.

## Streaming segments

```bash
# Single-rendition HLS for a static host (VOD)
ffmpeg -i in.mp4 -c:v libx264 -crf 22 -g 60 -keyint_min 60 -sc_threshold 0 -c:a aac -b:a 128k \
  -f hls -hls_time 6 -hls_playlist_type vod -hls_segment_filename 'hls/seg_%03d.ts' hls/index.m3u8
```

Fixed GOP (`-g` = 2 s worth of frames) keeps segments equal length. For adaptive bitrate
ladders, produce one rendition per resolution and a master playlist (`-var_stream_map`),
or use a packaging service.

## Audio inside video

```bash
ffmpeg -i in.mp4 -af "volume=0.5" -c:v copy quieter.mp4             # halve volume
ffmpeg -i in.mp4 -an -c:v copy silent.mp4                           # drop audio
ffmpeg -i video.mp4 -i music.m4a -map 0:v -map 1:a -c:v copy -shortest replaced.mp4
```

Loudness normalisation and cleanup belong to the audio-processing skill.
