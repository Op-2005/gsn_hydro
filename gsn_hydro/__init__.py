"""gsn_hydro: certificates for agentic scientific work, tested on hydrology.

The package is being reorganized (see docs/REWIRE_PLAN.md). Two things live
here during the migration:

  legacy/   the prototype audited at commit ee0edba, frozen and importable as
            gsn_hydro.legacy.*. Every number in results/legacy/ was produced by
            this code. It is kept runnable so those results stay reproducible;
            it is not the direction of the project.

  core/, kernel/, trace/, agents/, decide/, hydro/, cases/
            the two-layer certificate architecture described in
            docs/ARCHITECTURE.md. Added from Phase 1 onward.

New work does not import from legacy/.
"""
