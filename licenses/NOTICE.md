# 서드파티 고지

이 음성 번들은 아래 공개 소프트웨어와 모델을 **고치지 않고** 추려 담은 것이다.
각 구성 요소는 자기 라이선스를 따른다. 라이선스 전문은 이 폴더에 같이 들어 있다.

번들을 굽는 스크립트: <https://github.com/sysilion/deskmate-voice> (MIT)

## sherpa-onnx v1.13.8 — Apache-2.0

- 담긴 것: `bin/sherpa-onnx-offline-tts`(Windows 는 `.exe`), Windows 의 `sherpa-onnx-c-api.dll`, `sherpa-onnx-cxx-api.dll`
- 출처: <https://github.com/k2-fsa/sherpa-onnx/releases/tag/v1.13.8>
- 소스: <https://github.com/k2-fsa/sherpa-onnx/tree/v1.13.8>
- 전문: `sherpa-onnx-LICENSE.txt`

실행 파일에는 sherpa-onnx 가 빌드할 때 함께 정적으로 링크한 구성 요소가 들어 있다.
그중 espeak-ng(GPL-3.0 이상)가 포함되므로 **실행 파일 전체는 GPL-3.0 조건으로 배포된다.**
링크된 구성 요소와 그 정확한 버전은 위 소스의 `cmake/` 폴더에 고정되어 있다
(openfst, kaldi-decoder, kaldi-native-fbank, cppjieba 등).

## espeak-ng — GPL-3.0 이상

- 담긴 것: 실행 파일 안의 espeak-ng 라이브러리, `espeak-ng-data/` 의 발음 데이터
- 소스(sherpa-onnx v1.13.8 이 쓰는 커밋):
  <https://github.com/csukuangfj/espeak-ng/tree/ed530aa113046142eb5115cf2fc9157854d0ffe1>
- 전문: `espeak-ng-COPYING.txt`(GPL-3.0). 일부 파일은 `espeak-ng-COPYING.APACHE.txt`,
  `espeak-ng-COPYING.BSD2.txt`, `espeak-ng-COPYING.UCD.txt` 의 조건을 따른다.

GPL-3.0 에 따라 위 주소에서 대응하는 소스 전체를 받을 수 있다.

## piper-phonemize — MIT

- 담긴 것: 실행 파일 안의 발음 변환 코드
- 소스: <https://github.com/csukuangfj/piper-phonemize/tree/f3ff95afc03640bc1399e113e83361192a2fafb4>
- 전문: `piper-phonemize-LICENSE.txt`

## ONNX Runtime 1.28.2 — MIT

- 담긴 것: `lib/` 의 `libonnxruntime.dylib` / `libonnxruntime.so` / `onnxruntime.dll`
- 소스: <https://github.com/microsoft/onnxruntime/tree/v1.28.2>
- 전문: `onnxruntime-LICENSE.txt`, 서드파티 고지 `onnxruntime-ThirdPartyNotices.txt`

## 한국어 음성 `ko_KO-kss_low` — CC0-1.0

- 담긴 것: `ko_KO-kss_low.onnx`, `ko_KO-kss_low.onnx.json`, `tokens.txt`
- 원본 모델: MycroftAI mimic3-voices
  <https://github.com/MycroftAI/mimic3-voices/tree/master/voices/ko_KO/kss_low>
- ONNX 변환본: <https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models>
  (`vits-mimic3-ko_KO-kss_low.tar.bz2`)
- 전문: `mimic3-ko_KO-kss_low-LICENSE.txt`

모델은 Kyubyong Park 의 KSS 데이터셋(Korean Single Speaker Speech Dataset)으로 학습되었다.
데이터셋 배포처는 데이터셋 자체를 CC BY-NC-SA 4.0 으로 표기한다.
<https://www.kaggle.com/datasets/bryanpark/korean-single-speaker-speech-dataset>
