# Third-party dependencies and distribution boundaries

The app and source ZIP contain RidgewayX code and configuration. The installer obtains Python wheels and alignment data from upstream endpoints. Resolve, SubAssist, their resources, FFmpeg binaries and project databases are supplied separately by their publishers.

- WhisperX 3.8.6 is BSD-2-Clause. [Package record](https://pypi.org/project/whisperx/3.8.6/)
- PyTorch and TorchAudio ship their own BSD-family licence notices. The TorchAudio pipeline documentation attributes the English wav2vec2 checkpoint to its original MIT release. [PyTorch licence](https://github.com/pytorch/pytorch/blob/v2.8.0/LICENSE), [TorchAudio licence](https://github.com/pytorch/audio/blob/v2.8.0/LICENSE), [checkpoint documentation](https://docs.pytorch.org/audio/2.1.1/generated/torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.html)
- The NLTK library is Apache-2.0. The punkt_tab archive is listed separately in NLTK's data index, with its own README and checksum. Review those dataset terms before repackaging it. [NLTK project](https://github.com/nltk/nltk), [NLTK data index](https://github.com/nltk/nltk_data/blob/gh-pages/index.xml)
- FFmpeg is invoked as an external program from the user's existing SubAssist install. Its publisher's notices travel with that install. FFmpeg's obligations depend on the particular build. [FFmpeg legal documentation](https://ffmpeg.org/legal.html)
- The official Python prerequisite carries PSF licence terms. [Python licence](https://docs.python.org/3/license.html)
- The pinned transitive package metadata and notice-file names are in [dependency-license-inventory.csv](dependency-license-inventory.csv). Missing or incomplete metadata requires upstream review before redistributing those packages. No binary wheel, virtual environment or model is included in the GitHub release.

The independently written integration remains private. The project assigns no public licence to RidgewayX code.
