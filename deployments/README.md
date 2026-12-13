# Deployments

Each directory records one machine's installation:

- `config.json` is the configuration that generates the machine's installer.
  It lists what the next full run installs, which can be more than is
  installed now.
- `STATUS.md` records what is installed, how the modules are published, what
  was validated, and what is pending.

Generate a machine's installer from its record:

```sh
python3 install.py --output install.sh deployments/MACHINE/config.json
```

Update `STATUS.md` after every run on the machine, including partial runs such
as adding one tool. `test_install.py` checks that every `config.json` here is a
valid configuration, so a change to the installer's dependencies must update
these files too.

Records name machines by short name only. They do not include host names, user
names, or credentials.
