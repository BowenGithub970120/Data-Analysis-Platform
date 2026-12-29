function o(o="id"){return"undefined"!=typeof crypto&&"function"==typeof crypto.randomUUID?`${o}-${crypto.randomUUID()}`:`${o}-${Date.now()}-${Math.random().toString(36).slice(2,10)}`}export{o as s};
