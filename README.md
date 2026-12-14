# keyboard-ai

A Windows port of the [makes-sense keyboard](https://huggingface.co/makes-sense/keyboard-36kb): a 36 KB character-level
transformer that completes words and fixes typos, running on your PC instead of inside a keyboard's firmware.

- **Ghost text:** pause while typing and a tooltip shows the rest of the word. **Tab** accepts it.
- **Typo fix:** after a space, a misspelled word is retyped if the model is confident.
- **Ctrl+Alt+Space** toggles it (turn it off in password fields; Windows doesn't say which field you're in).

Everything runs locally. It watches every key you type but sends nothing anywhere.
`log.txt` (debug log, git-ignored) records typed text, so delete it when you're done.

## Run

```
pip install -r requirements.txt
python setup.py      # clones upstream code and downloads the model (~270 KB)
python app.py        # or start.bat
```

`python selfcheck.py` runs the model without the keyboard hook.

## Not ported

Key lighting, the secret scanner and the abusive-message guard from the on-keyboard version.
Chrome/Electron apps expose no text cursor position, so the tooltip appears by the mouse pointer there.

## Credits and licences

The model, word list and decision rules are from [makes-sense](https://huggingface.co/makes-sense) (model: Apache-2.0)
and its code in [narasim-teja/halo](https://github.com/narasim-teja/halo) (branch `work`, `makes_sense/`, under the
Halo licence). They are downloaded by `setup.py`, not included here. The code in this repo is MIT.
