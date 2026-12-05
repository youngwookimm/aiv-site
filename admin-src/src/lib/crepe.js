// Crepe (Milkdown) setup shared by the editor and the round-trip check.
import { Crepe } from '@milkdown/crepe'
import { photoRow, photoRowConfig, insertPhotoRow } from './photo-row.js'

const rowIcon = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="6" width="8" height="12" rx="1.5"/><rect x="13" y="6" width="8" height="12" rx="1.5"/></svg>'

/** A Crepe editor with the site's settings and photo rows. */
export function makeCrepe({ root, defaultValue, ...options }) {
  const crepe = new Crepe({ root, defaultValue, ...crepeOptions(options) })
  crepe.editor
    .config((ctx) => ctx.update(photoRowConfig.key, (config) => ({ ...config, upload: options.upload, proxy: options.proxyDomURL })))
    .use(photoRow)
  return crepe
}

export function crepeOptions({ allowCode = false, upload, proxyDomURL, placeholder = '' }) {
  return {
    features: {
      [Crepe.Feature.Latex]: false,
      [Crepe.Feature.Table]: false,
      [Crepe.Feature.AI]: false,
      [Crepe.Feature.TopBar]: false,
      [Crepe.Feature.CodeMirror]: allowCode,
    },
    featureConfigs: {
      [Crepe.Feature.ImageBlock]: {
        onUpload: upload,
        blockOnUpload: upload,
        inlineOnUpload: upload,
        proxyDomURL,
        blockUploadButton: '사진 고르기',
        blockUploadPlaceholderText: '또는 사진을 여기에 끌어다 놓으세요',
        blockCaptionPlaceholderText: '사진 설명 (사진 아래에 보입니다)',
        blockConfirmButton: '확인',
        inlineUploadButton: '사진 고르기',
        inlineUploadPlaceholderText: '또는 사진을 끌어다 놓으세요',
        inlineConfirmButton: '확인',
      },
      [Crepe.Feature.BlockEdit]: {
        textGroup: {
          label: '글',
          text: { label: '본문' },
          h1: null,
          h2: { label: '소제목' },
          h3: { label: '작은 소제목' },
          h4: null,
          h5: null,
          h6: null,
          quote: { label: '인용' },
          divider: { label: '구분선' },
        },
        listGroup: { label: '목록', bulletList: { label: '글머리 목록' }, orderedList: { label: '번호 목록' }, taskList: null },
        advancedGroup: { label: '넣기', image: { label: '사진 한 장' }, codeBlock: allowCode ? { label: '코드' } : null, table: null, math: null },
        buildMenu: (builder) => {
          builder.getGroup('advanced').addItem('photo-row', { label: '사진 여러 장 (한 줄에)', icon: rowIcon, onRun: insertPhotoRow })
        },
      },
      [Crepe.Feature.Placeholder]: { text: placeholder || '내용을 쓰세요. / 를 누르면 소제목·목록·사진을 넣을 수 있습니다.', mode: 'block' },
      [Crepe.Feature.Toolbar]: { boldLabel: '굵게', italicLabel: '기울임', strikethroughLabel: '취소선', codeLabel: '코드', linkLabel: '링크' },
      [Crepe.Feature.LinkTooltip]: { inputPlaceholder: '링크 주소를 붙여 넣고 Enter' },
    },
  }
}
