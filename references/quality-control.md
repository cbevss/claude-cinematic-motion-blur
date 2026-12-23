# Quality control

## Before rendering

- [ ] Delivery fps and resolution fixed; blur in px computed at delivery resolution
- [ ] Angle and Position recorded for each shot, same for all layers of a composite
- [ ] Retime curves final
- [ ] Simulations baked; keys extend one frame past the range
- [ ] Blender audit run on the fastest frame of each move, all `within_tolerance` at 0.5 px

## On the test frame (100 percent view)

- [ ] Streak length within 10 percent (at least 1 px) of `shutter.py` prediction
- [ ] Curved motion gives curved streaks
- [ ] No separate copies; adjacent sub-frame spacing at most 1 px on hard edges, 2 px on soft
- [ ] Streak centred, leading or trailing exactly as Position says
- [ ] Bright streaks not darker than a linear average predicts (w / L of peak for a thin feature)
- [ ] No halo or background bleeding over foreground (vector and EEVEE post blur)
- [ ] Noise inside streaks no worse than the rest of the frame after denoising

## In motion at delivery rate

- [ ] Pans slower than 7 s per frame width at 24 fps, or accepted deliberately
- [ ] Wheels and rotors read in the intended direction
- [ ] Text readable when it needs to be
- [ ] No pop at cuts, first and last frames
- [ ] No flicker against plates lit by mains-powered lamps

## File checks

- [ ] `ffprobe -count_frames -show_entries stream=nb_read_frames,r_frame_rate` matches the plan
- [ ] Anything not watched in motion is listed as not watched
