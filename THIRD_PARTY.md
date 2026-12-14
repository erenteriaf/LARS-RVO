# Third-party code

The whole repository is under the MIT license (`LICENSE`), except the code listed here. These files carry no license header
because several are pinned by sha256 in the deployment manifests; this list stands in for it.

| file | origin | license |
|---|---|---|
| `theory_sim/v12/orca_dd.py`: linear program (`linearProgram1/2/3`) and minimal correction `u_vector` | Python translation of the RVO2 Library, © 2008 University of North Carolina at Chapel Hill; J. van den Berg, S. J. Guy, J. Snape, M. C. Lin, D. Manocha (github.com/snape/RVO2) | Apache-2.0, `LICENSES/Apache-2.0.txt` |
| `theory_sim/v12b_v3/geom.py`: `u_vector_side` | modified copy of `u_vector` above: keeps the side of the VO leg between steps | Apache-2.0 |
| `theory_sim/comparadores/metodos/avocado_dd.py`: class `ObsCodigo` | rewrite of `computeAlphas` from AVOCADO, © 2024 University of Zaragoza (github.com/dmartinezbaselga/AVOCADO, `src/Agent.cpp`) | AGPL-3.0-or-later, `LICENSES/AGPL-3.0.txt` |

The rest of `avocado_dd.py` and of `v12/` is original. The methods of the papers cited in `theory_sim/comparadores/README.md`
were implemented from their text; only the pieces in this table follow published code.
