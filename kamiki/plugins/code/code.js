/*
Kamiki Code
===========

Author: Akshay Mestry <xa@mes3.dev>
Created on: 21 December 2026
Last updated on: 21 December 2026

The copy button of a code block. It copies the code with no line numbers, no
prompts and no output, shows a tick and tells a screen reader. A block with
only output copies as it is.
*/

(() => {
    'use strict';

    const LEFT_OUT = '.linenos, .gp, .go';
    const { attempt, copyText, say, showCopied } = window.Kamiki;

    function codeOf(button) {
        const pre = [...button.parentElement.querySelectorAll('pre')].at(-1);
        const code = pre.cloneNode(true);
        code.querySelectorAll(LEFT_OUT).forEach((part) => part.remove());
        const text = code.textContent.trim() ? code : pre;
        return text.textContent.trimEnd();
    }

    function initCopy() {
        document.querySelectorAll('.km-code__copy').forEach((button) => {
            button.addEventListener('click', () => {
                copyText(codeOf(button)).then((copied) => showCopied(
                    button,
                    copied,
                    say(copied ? 'code.copied' : 'code.failed'),
                ));
            });
        });
    }

    attempt(initCopy);
})();
