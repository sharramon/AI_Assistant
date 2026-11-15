Add a function `slugify(text: str) -> str` to the package `textkit` in your working folder, in a new file `textkit/slug.py`.

It turns a title into a URL slug: lowercase; every run of characters that are not ASCII letters or digits becomes one hyphen; no hyphen at the start or at the end. So `slugify("Hello, World!")` is `"hello-world"`, and a text with no letter or digit gives `""`.

Write its tests in a new file `tests/test_slug.py` (pytest): the two examples above and at least one more of your own. Run them from your working folder with the Python you were given (`-m pytest -q`), and fix what fails until they all pass. Change nothing else.

End with one line saying how many tests pass.
