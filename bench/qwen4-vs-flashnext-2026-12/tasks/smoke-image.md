# Image-read smoke (stage O)

Not a benchmark task. Stage O runs it once per arm before the 3D tasks: the session must read a PNG with the
OpenCode read tool and go on. In stages D and N the server refused image input and OpenCode ended the session.

## Prompt

Write a file shape.html that draws one red circle on a white background. Render it to a PNG named shape.png with headless Chrome: run "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --screenshot=shape.png --window-size=400,300 file://$PWD/shape.html. Then open shape.png with your read tool and look at the image. Write one sentence that says the color and the shape you see in the image.

## Arquivo

result.txt

## Rubrica

- text: circle
