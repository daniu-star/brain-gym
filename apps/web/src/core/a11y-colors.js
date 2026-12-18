// 由 tools/gen_a11y_colors.py 生成，请勿手改；逐条明细见 docs/a11y-colors.json。
// 键是 layout.js / evidence-layout.js 里的节点 id，值是「为了达到 4.5 而调到的最浅色」。
// 只动明度不动色相；?refstate=1（视觉回归）下不生效。
export const A11Y_COLORS = {"66:28":"#3E3C38","66:30":"#FFFCF9","66:31":"#EDE9E4","66:32":"#D6CEC2","66:35":"#C6BBA9","66:29":"#2B2824","66:27":"#2B2620","66:40":"#F4EAD8","66:54":"#C6BBAB","66:57":"#D2C9BC","66:60":"#C6BBAB","66:63":"#C7BCAC","66:78":"#C8BDAB","ev:9":"#69645B","ev:10":"#666259","ev:15":"#676156","ev:16":"#696358","ev:43":"#615C52","ev:53":"#615C54","ev:58":"#5A5042","ev:59":"#8C8579","ev:60":"#8C8579","66:169":"#2D2B27","66:170":"#272624","66:201":"#E3DBCE","66:217":"#F2B177","66:296":"#CCC0AB","66:298":"#FDFDFC","66:303":"#EEEBE6","66:306":"#252422"};

export function a11yColor(id) {
  return Object.prototype.hasOwnProperty.call(A11Y_COLORS, id) ? A11Y_COLORS[id] : null;
}
