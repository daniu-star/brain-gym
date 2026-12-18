/**
 * 视口判定：什么时候该切成手机画板（07-mobile）。
 *
 * 判定依据不是「设备是不是手机」，而是「看板缩到还剩多少字」。
 * 1440 宽的看板缩到 1024 时 15px 只有 10.7px，缩到 768 时只剩 8px ——
 * 那时候再坚持「1:1 看板」等于把字交给缩放去杀，所以宁可换成手机画板。
 *
 * 阈值 1100 的来历：
 *   1440 × (1100/1440) = 1100 → scale 0.764，15px → 11.5px，不可接受
 *   桌面常见 1280 / 1440 / 1920 全部走看板；
 *   平板竖屏 1024 / 768、手机 390 全部走手机画板。
 */
export const NARROW_WIDTH = 1100;
export const MOBILE_BOARD_W = 390;

/** 该不该用手机画板。 */
export function isNarrow() {
  try {
    return window.innerWidth < NARROW_WIDTH;
  } catch {
    return false;
  }
}

export default { isNarrow, NARROW_WIDTH, MOBILE_BOARD_W };
