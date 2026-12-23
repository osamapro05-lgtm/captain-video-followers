# Big Word: huge words standing behind the speaker's head, neon scenes, quick blurs

- One small line (`"small": true`, 60 to 70 px) sets up **one huge word** (200 to 400 px) that stands *behind* the speaker's head. The huge word is the one that carries the meaning: the number, the problem, the result.
- A word appears when it is spoken (`in` = its start in the transcript) and stays until the idea ends (`out`). Words wider than the screen shrink by themselves.
- `y` is the middle of the word. The bottom third of the huge word sits behind the top of the head: read the head position from the sheet, then set `y` just above it. A small line with `"layer": "front"` goes on the chest or lower, on a dark plate.
- `colors`: `main`, `hot` and `soft` gradients. Take them from the scene (clothes, room), and use `hot` for the word that matters most.
- `shade`: a CSS gradient over the background so words read. Dark scene: dark shade and white small lines. Bright room: a white shade, dark small lines (`"color": "#..."`) and `"light": true`.
- `dark`: one scene (two at most) where the speaker stands inside a glowing frame on a dark background. Use it for the most important claim. `head_x` and `feet_y` are the speaker's position in the original frame, and `scale` makes them bigger. Words there use `soft`.
- `scenes`: a time for each new idea, in a pause. Each one gets a quick blur and a new slow zoom.
- `cards`: real pictures (jpg/png) that the person gives you, in `work/<name>/cards/`, only when the word is about that thing. `icons`: check, search, alert, bed, heart, sound, cut, bolt, dumb, smile, shield, home.
