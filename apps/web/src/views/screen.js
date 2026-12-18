// 通用屏视图：把设计稿里的一屏原样铺出来。
// 用途：W1 先把 11 屏静态铺齐，验证「设计稿 → 前端」这条链路；交互与数据绑定按屏逐个加。
//
// 约定：**不在这层写任何文案**，文案一律来自 layout.js（= Ardot 页 66:1）。
// 需要随数据变化的字，用 opts.overrides(state) 覆盖值，不新造句子。

import { renderScreen } from '../core/render.js';

/**
 * @param {string} name 屏名（layout.js 的 key）
 * @param {object} o
 *   - height:     该屏设计高度（默认 900；落地页 2010）
 *   - training:   该屏属于训练路由（零转场、零动效）
 *   - overrides:  (state, params) => ({ 节点id: 文案 } | undefined)
 *   - decorate:   (el, node, state) => void   加交互标记 / 语义
 *   - attrs:      (state, params) => ({ 节点id: {...} })
 *   - hooks:      (stage, state) => void      视图自己的装配（滚动、焦点等）
 */
export function screenView(name, o = {}) {
  const height = o.height ?? 900;
  return ({ params, state, training }) => {
    const stage = renderScreen(name, {
      overrides: o.overrides ? o.overrides(state, params) ?? {} : {},
      decorate: o.decorate ? (el, n) => o.decorate(el, n, state, params) : undefined,
      attrs: o.attrs ? o.attrs(state, params) ?? {} : undefined,
    });
    if (height !== 900) {
      stage.style.setProperty('--board-h', `${height}px`);
      stage.classList.add('screen--tall');
    }
    if (training || o.training) stage.dataset.mode = 'training';
    if (o.hooks) o.hooks(stage, state, params);
    return stage;
  };
}

export default screenView;
