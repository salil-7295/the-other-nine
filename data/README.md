# Data

No data is stored in this repository. `othernine review <match id>` and `othernine check` fetch what they need from [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (MIT licence), at the revision this project was tested on (`4340d27`). One match is about 90 MB. Files are kept in `~/.cache/othernine`; change that with `OTHERNINE_HOME`.

Already have a clone of the SkillCorner repository (with git-lfs)? Point to its data folder and nothing is downloaded:

```bash
export OTHERNINE_DATA=/path/to/opendata/data
```
