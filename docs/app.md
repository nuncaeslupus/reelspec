# Make a video in the window

`reelspec app` opens a window in your browser with your video, its controls and a chat. You
click what you want to change, or ask for it in your words. The window is a page of your own
computer, and your video stays there; only the chat, when you use it, talks to Claude.

![The window: the video, the controls of the title that was clicked, and the chat](app.webp)

## Start

1. Install it: `pip install "reelspec[app]"`, then run `reelspec setup` once.
2. For the chat, install [Claude Code](https://claude.com/claude-code) and sign in to it once.
   Without it all the rest works.
3. Open a terminal in the folder of your video, new or not, and run `reelspec app`.

In an empty folder, say in the chat what your video is about, or start from an example.

## What you can do

| You want to | Do this |
|---|---|
| Change words, a colour, a size | Click it in the video; its controls are on the right. A double click goes to the words |
| Change when it comes in or goes | Click it, then `Time` on the right |
| Take something out | Click it and press Delete, or the bin on the right. Where there is no bin, as in the parts of a ready-made scene, ask the chat |
| Change the colours of the whole video | Click nothing (Esc), and choose on the right |
| Ask for anything else | Write it in the chat: "a 15 second intro for my cooking channel", "make it shorter". Click something first to talk about it |
| Go back | Undo, or `History` for any earlier moment. Under each answer of the chat, `Undo this` takes back all it did |
| See it over your own video | `My footage`, and choose the file. Say from which moment it starts. It is only to look at: it is not in the export |
| Play | Space plays, the arrows move a frame, up and down go from scene to scene |

## Get the file

`Export` leaves the file in the folder `exports`, beside your video:

- **For a video editor**: a MOV without background, to put over your footage in your editor.
- **To publish**: an MP4.
- **For a web page**: a GIF.
- **A quick look**: a small MP4, ready much sooner.

If something would look wrong, such as text that runs past the edge, it says so before making
the file. You can fix it or export anyway.

## Good to know

- Every change is saved in your storyboard file at once, so you can also open that file in an
  editor, or have an agent change it: the window follows.
- The chat uses your own Claude Code and its plan or key. reelspec never sees your password.
  What you write, and the storyboards it reads, go to Anthropic as in any Claude Code
  conversation; your footage never does.
- The chat can read the storyboards of that folder, see the pictures and clips they show, and
  change the open one or make new ones. It opens no other file.
- To end, choose `Quit reelspec` in the menu with the name of your video, or press Ctrl+C in
  the terminal.
