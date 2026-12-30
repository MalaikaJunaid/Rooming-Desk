function illustration() {
  // Vector hotel stationery ornament. The geometry is independent of data.
  const fan = Array.from(
    { length: 33 },
    (_, i) =>
      `<path transform="rotate(${i * 4.4 - 70} 300 257)" d="M300 257V${i % 2 ? 36 : 23}"/>`,
  ).join("");
  const windows = (x, y, count, cols, dx = 11) =>
    Array.from({ length: count }, (_, i) =>
      Array.from(
        { length: cols },
        (_, j) =>
          `<rect x="${x + j * dx}" y="${y + i * 12}" width="4" height="6" fill="${(j * 2 + i) % 4 === 0 ? "#e4c08b" : "#78947F"}" opacity="${0.45 + ((i + j) % 3) * 0.18}" />`,
      ).join(""),
    ).join("");
  const palm = `<g fill="#102F27" stroke="#AD955F" stroke-width=".75"><path d="M0 0Q-20 55 -13 115h9Q-10 52 0 0"/>${Array.from({ length: 13 }, (_, i) => `<g transform="rotate(${-126 + i * 21})"><path d="M0 0 Q-25 -47 -3 -85Q9 -49 0 0Z" fill="${i % 2 ? "#185844" : "#102F27"}"/><path d="M0 0 Q-10 -53 -3 -85" fill="none"/></g>`).join("")}</g>`;
  return `<svg class="scene" viewBox="0 0 570 345" aria-hidden="true"><g fill="none" stroke="#B08A4F" stroke-width=".8"><g opacity=".52">${fan}<circle cx="300" cy="257" r="209"/><circle cx="300" cy="257" r="220"/></g><path d="M65 265h476m-410 9h343"/><path d="M144 264V169a156 156 0 0 1 312 0v95M153 264V169a147 147 0 0 1 294 0v95"/></g><circle cx="300" cy="170" r="93" fill="#B08A4F"/><circle cx="300" cy="170" r="86" stroke="#E6C992" fill="none"/><g fill="#78947F"><path d="M85 263v-45h26v-19h23v45h24v-86h29v40h20v-75h24v138zm245 0V145h28v-15l13 9v39h24v-22h23v70h18v-43l18-14v94z"/></g><g fill="#185844" stroke="#E1BE85" stroke-width="1.2"><path d="M104 265v-35h27v-48h50v82zm93 0v-82h22v-13h28v95zm155 0v-65h37v-32l28 20v77zm80 0v-50h42v50z"/><path fill="#102F27" d="M232 265v-64h9v-24h14v-22h13v-29h11v-18h8V88h7V76h4l3-52 2 67h6v30h8v19h9v46h10v22h14v57z"/><path d="M301 83v180m-7-170v170m-7-147v147m-8-130v130m-11-104v104m-13-83v83m54-136v136m8-117v117m9-71v71M171 166q-65 38-50 99h62q19-46-12-99z"/><path d="M171 166q-26 43-27 99m24-91v91m-34-53h53m-62 26h67"/></g>${windows(202, 192, 6, 4, 10)}${windows(355, 205, 5, 6, 10)}<g transform="translate(477 193) scale(.65)">${palm}</g><g transform="translate(517 150) scale(1)">${palm}</g><g transform="translate(75 217) scale(.42)">${palm}</g><path d="M34 266H560" stroke="#CEAB73"/>${Array.from({ length: 9 }, (_, i) => `<path stroke="${i % 2 ? "#78947F" : "#B08A4F"}" opacity=".7" d="M${100 + i * 17} ${277 + i * 6}h${280 - i * 24}m15 0h${80 - i * 7}m-230 0h-50"/>`).join("")}<g stroke="#f2ebdd" fill="none"><path d="M395 77q8 0 12 6 3-8 10-9m-38 16q6 0 9 4 2-5 8-6M188 92q6 0 11 6 3-6 11-7"/></g></svg>`;
}
