import { useEffect, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';

export default function CodingEditor({ code, language, onChange }) {
  const [languageExtension, setLanguageExtension] = useState(null);

  useEffect(() => {
    let isActive = true;
    setLanguageExtension(null);
    const loadExtension = language === 'python'
      ? import('@codemirror/lang-python').then(({ python }) => python())
      : language === 'java'
        ? import('@codemirror/lang-java').then(({ java }) => java())
        : import('@codemirror/lang-javascript').then(({ javascript }) => javascript());

    loadExtension.then((extension) => {
      if (isActive) setLanguageExtension(extension);
    });

    return () => {
      isActive = false;
    };
  }, [language]);

  return (
    <CodeMirror
      value={code}
      onChange={onChange}
      height="420px"
      theme="dark"
      extensions={languageExtension ? [languageExtension] : []}
      basicSetup={{ lineNumbers: true, foldGutter: true, tabSize: 4 }}
      className="text-xs"
    />
  );
}