# A stand-in for Unity

Unity cannot run in our tests: it needs a licence of its own. These files are written by us, with none of
Unity's code in them, from what we know of its public interface. Its documentation could not be opened where they were written, so
no signature here has been compared with it. They hold only the members that our package uses, and just enough behaviour to run it: a loop of
frames, coroutines, a screen with one colour, and the older and the newer input.

`../../test_unity.py` compiles the package against them, with the references and defines that its `.asmdef` files name, and then
plays. That finds mistakes in our code. It cannot find a mistake in what we believe about Unity: the README of the package has a
checklist for somebody who has it.
