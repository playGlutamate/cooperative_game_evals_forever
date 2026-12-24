"use strict";
// What the pages with several films at once share: a film without controls of its own, and small helpers.

const NINE = Object.keys(TITLES);
const make = (tag, props = {}, ...kids) => {
  const { data, ...rest } = props, e = Object.assign(document.createElement(tag), rest);
  Object.assign(e.dataset, data); e.append(...kids.filter(Boolean));
  return e;
};

// One film among several. It has a picture and nothing else; the page around it shows the rest.
class Runner extends Player {
  direct() {
    const { clock, film } = this;
    this.timeline = { length: clock.length, at: clock.at, frame: (s) => Math.min(film.count - 1, clock.frame(s)), second: (f) => clock.second(f), rate: (s) => clock.rate(s), scenes: clock.scenes, shared: [], together: () => false };
    this.director = new Director(film, this.world, this.timeline, this.calm);
  }
  labels() {}
  input() {}
  hud() {}
}

const NS = "http://www.w3.org/2000/svg";
const shape = (tag, attributes, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v); e.append(...kids); return e; };
