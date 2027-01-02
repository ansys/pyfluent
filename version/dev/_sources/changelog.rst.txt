.. _ref_release_notes:

Release notes
#############

This document contains the release notes for the project.

.. vale off

.. towncrier release notes start

`0.45.1 <https://github.com/ansys/pyfluent/releases/tag/v0.45.1>`_ - December 08, 2026
======================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Repair release documentation changelog
          - `#5684 <https://github.com/ansys/pyfluent/pull/5684>`_


`0.45.0 <https://github.com/ansys/pyfluent/releases/tag/v0.45.0>`_ - November 26, 2026
======================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Resilient mode
          - `#5571 <https://github.com/ansys/pyfluent/pull/5571>`_

        * - Add CaseSnapshot to apply the complete setup of a case to solver sessions
          - `#5573 <https://github.com/ansys/pyfluent/pull/5573>`_

        * - Switch_to_meshing stable feature
          - `#5634 <https://github.com/ansys/pyfluent/pull/5634>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Raise proper error in SVAR \`get_data\` for large cases.
          - `#5542 <https://github.com/ansys/pyfluent/pull/5542>`_

        * - Remove \`arguments\` from \`state\` of task objects.
          - `#5604 <https://github.com/ansys/pyfluent/pull/5604>`_

        * - Get callable objects type hints for settings commands.
          - `#5605 <https://github.com/ansys/pyfluent/pull/5605>`_

        * - Auto suggestion for workflow and task objects.
          - `#5623 <https://github.com/ansys/pyfluent/pull/5623>`_

        * - Fix callback self-unregistration to release its active solver hold without
              disrupting event streaming. Add interrupt/resume iteration-count tests and
              run-control guidance.
          - `#5639 <https://github.com/ansys/pyfluent/pull/5639>`_

        * - Support solver callback self-unregistration and interrupt/resume
          - `#5640 <https://github.com/ansys/pyfluent/pull/5640>`_

        * - Command arg names in docs.
          - `#5642 <https://github.com/ansys/pyfluent/pull/5642>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add a ``set_zone_type`` example to the wildcards section of the solver settings user guide.
          - `#5593 <https://github.com/ansys/pyfluent/pull/5593>`_

        * - Update meshing named objects and user guide improvements.
          - `#5627 <https://github.com/ansys/pyfluent/pull/5627>`_

        * - Add a reference to MCP banner in the documentation.
          - `#5641 <https://github.com/ansys/pyfluent/pull/5641>`_

        * - Update CONTRIBUTORS.md with the latest contributors
          - `#5646 <https://github.com/ansys/pyfluent/pull/5646>`_

        * - Make execution.using canonical and clarify the solver API docs
          - `#5653 <https://github.com/ansys/pyfluent/pull/5653>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add 429 support for pulling images
          - `#4940 <https://github.com/ansys/pyfluent/pull/4940>`_

        * - Add AGENTS.md
          - `#5449 <https://github.com/ansys/pyfluent/pull/5449>`_

        * - Update CHANGELOG for v0.44.0
          - `#5592 <https://github.com/ansys/pyfluent/pull/5592>`_

        * - Support Fluent 27R2.
          - `#5597 <https://github.com/ansys/pyfluent/pull/5597>`_

        * - Update CHANGELOG for v0.43.1
          - `#5607 <https://github.com/ansys/pyfluent/pull/5607>`_

        * - Migrate fork PR (5594)
          - `#5608 <https://github.com/ansys/pyfluent/pull/5608>`_

        * - Migrate fork PR (5599)
          - `#5609 <https://github.com/ansys/pyfluent/pull/5609>`_

        * - Migrate fork PR (5600)
          - `#5610 <https://github.com/ansys/pyfluent/pull/5610>`_

        * - Migrate fork PR (5466)
          - `#5612 <https://github.com/ansys/pyfluent/pull/5612>`_

        * - Migrate fork PR (5603)
          - `#5618 <https://github.com/ansys/pyfluent/pull/5618>`_

        * - Migrate fork PR (5615)
          - `#5619 <https://github.com/ansys/pyfluent/pull/5619>`_

        * - Migrate fork PR (5602)
          - `#5620 <https://github.com/ansys/pyfluent/pull/5620>`_

        * - Migrate fork PR (5601)
          - `#5621 <https://github.com/ansys/pyfluent/pull/5621>`_

        * - Migrate fork PR (5595)
          - `#5622 <https://github.com/ansys/pyfluent/pull/5622>`_

        * - Update force Update stable Fluent image to include 27R2 image.
          - `#5626 <https://github.com/ansys/pyfluent/pull/5626>`_

        * - (Minor) Clean up docs and tests before release.
          - `#5666 <https://github.com/ansys/pyfluent/pull/5666>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Move common settings dependencies into \`_tools\`.
          - `#5616 <https://github.com/ansys/pyfluent/pull/5616>`_

        * - Have shared commands for settings named objects.
          - `#5633 <https://github.com/ansys/pyfluent/pull/5633>`_

        * - Cheat-sheet updated
          - `#5638 <https://github.com/ansys/pyfluent/pull/5638>`_

        * - Deprecate direct value assignments for leaf nodes.
          - `#5643 <https://github.com/ansys/pyfluent/pull/5643>`_


`0.43.1 <https://github.com/ansys/pyfluent/releases/tag/v0.43.1>`_ - November 16, 2026
======================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.43.1
          - `#5606 <https://github.com/ansys/pyfluent/pull/5606>`_


`0.43.0 <https://github.com/ansys/pyfluent/releases/tag/v0.43.0>`_ - October 15, 2026
=====================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - REST settings services
          - `#5298 <https://github.com/ansys/pyfluent/pull/5298>`_

        * - Direct construction of Meshing workflow objects
          - `#5353 <https://github.com/ansys/pyfluent/pull/5353>`_

        * - Runtime typechecking
          - `#5375 <https://github.com/ansys/pyfluent/pull/5375>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Token parser for CaseReader.
          - `#5358 <https://github.com/ansys/pyfluent/pull/5358>`_

        * - _AllowedDomainNames.valid_name + _AllowedSurfaceIDs.__call__ + BaseTask.get_id
          - `#5369 <https://github.com/ansys/pyfluent/pull/5369>`_

        * - Maximum Fluent version's compatibility.
          - `#5381 <https://github.com/ansys/pyfluent/pull/5381>`_

        * - Support if command args are arbitrary dicts.
          - `#5398 <https://github.com/ansys/pyfluent/pull/5398>`_

        * - Environment variable update in the candidate_fluent_image.yml
          - `#5404 <https://github.com/ansys/pyfluent/pull/5404>`_

        * - 'GetAttrs' from settings.proto had AttrInfoMap as 'group_children' which has been updated to be 'children'.
          - `#5423 <https://github.com/ansys/pyfluent/pull/5423>`_

        * - 'InvalidPassword' Error while Fluent mode detection.
          - `#5431 <https://github.com/ansys/pyfluent/pull/5431>`_

        * - Warn about UNC working directories when launching Fluent on Windows.
          - `#5436 <https://github.com/ansys/pyfluent/pull/5436>`_

        * - Mode detection error while connecting to Fluent.
          - `#5437 <https://github.com/ansys/pyfluent/pull/5437>`_

        * - FluentMode._get_enum_map
          - `#5438 <https://github.com/ansys/pyfluent/pull/5438>`_

        * - Launch string for handling process count.
          - `#5447 <https://github.com/ansys/pyfluent/pull/5447>`_

        * - Message parsing for EventInfo.
          - `#5448 <https://github.com/ansys/pyfluent/pull/5448>`_

        * - Broken doc links and references.
          - `#5462 <https://github.com/ansys/pyfluent/pull/5462>`_

        * - Syntax for passing idle timeout via launcher.
          - `#5469 <https://github.com/ansys/pyfluent/pull/5469>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update Nightly Doc build to use correct version [skip tests].
          - `#5370 <https://github.com/ansys/pyfluent/pull/5370>`_

        * - Update \`from_connection\` user guide [skip tests]
          - `#5371 <https://github.com/ansys/pyfluent/pull/5371>`_

        * - Content updated
          - `#5373 <https://github.com/ansys/pyfluent/pull/5373>`_

        * - Docs updated & minor fixes
          - `#5374 <https://github.com/ansys/pyfluent/pull/5374>`_

        * - Update the api doc generation.
          - `#5379 <https://github.com/ansys/pyfluent/pull/5379>`_

        * - Minor improvement in docs
          - `#5391 <https://github.com/ansys/pyfluent/pull/5391>`_

        * - Hide private members from toctree in api docs [skip tests]
          - `#5394 <https://github.com/ansys/pyfluent/pull/5394>`_

        * - Examples update
          - `#5405 <https://github.com/ansys/pyfluent/pull/5405>`_

        * - Added the important note
          - `#5430 <https://github.com/ansys/pyfluent/pull/5430>`_

        * - Fix broken links in generated docs [skip tests]
          - `#5444 <https://github.com/ansys/pyfluent/pull/5444>`_

        * - Fix user-facing documentation issues as detected by sphinx warnings
          - `#5461 <https://github.com/ansys/pyfluent/pull/5461>`_

        * - Add Fluent's pro License limitation in 'Compatibility' section of the docs
          - `#5476 <https://github.com/ansys/pyfluent/pull/5476>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.43.dev0
          - `#5342 <https://github.com/ansys/pyfluent/pull/5342>`_

        * - Bump the dependencies group with 2 updates
          - `#5359 <https://github.com/ansys/pyfluent/pull/5359>`_

        * - Update flit-core requirement from <4,>=3.2 to >=3.2,<5
          - `#5360 <https://github.com/ansys/pyfluent/pull/5360>`_

        * - Update flit requirement from >=3.12.0 to >=4.0.2
          - `#5361 <https://github.com/ansys/pyfluent/pull/5361>`_

        * - Bump the dependencies group with 5 updates
          - `#5424 <https://github.com/ansys/pyfluent/pull/5424>`_

        * - Update flit requirement from >=4.0.2 to >=4.1.0
          - `#5425 <https://github.com/ansys/pyfluent/pull/5425>`_

        * - Bump the actions group with 14 updates
          - `#5426 <https://github.com/ansys/pyfluent/pull/5426>`_

        * - Bump version to v0.43.0
          - `#5488 <https://github.com/ansys/pyfluent/pull/5488>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update CHANGELOG for v0.42.0
          - `#5341 <https://github.com/ansys/pyfluent/pull/5341>`_

        * - Add a separate workflow in ci to promote Fluent image.
          - `#5350 <https://github.com/ansys/pyfluent/pull/5350>`_

        * - Avoid deleting the dev image in cleanup step
          - `#5364 <https://github.com/ansys/pyfluent/pull/5364>`_

        * - Safe parse docker images during clean up.
          - `#5365 <https://github.com/ansys/pyfluent/pull/5365>`_

        * - Update ansys-units version (>=0.10,<1.0)
          - `#5367 <https://github.com/ansys/pyfluent/pull/5367>`_

        * - Bump 'nltk' version to fix vulnerability.
          - `#5378 <https://github.com/ansys/pyfluent/pull/5378>`_

        * - Update CHANGELOG for v0.41.1
          - `#5384 <https://github.com/ansys/pyfluent/pull/5384>`_

        * - Update test and doc dependencies.
          - `#5439 <https://github.com/ansys/pyfluent/pull/5439>`_

        * - Update CHANGELOG for v0.41.2
          - `#5446 <https://github.com/ansys/pyfluent/pull/5446>`_

        * - Update CHANGELOG for v0.42.2
          - `#5451 <https://github.com/ansys/pyfluent/pull/5451>`_

        * - Update v272 in FluentVersion enum.
          - `#5457 <https://github.com/ansys/pyfluent/pull/5457>`_

        * - Restore 'launch_fluent' parameter docstring.
          - `#5465 <https://github.com/ansys/pyfluent/pull/5465>`_

        * - Remove specific warning mentioning 'unreleased or development version' of Fluent.
          - `#5487 <https://github.com/ansys/pyfluent/pull/5487>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updated from using() to ContextVar
          - `#5318 <https://github.com/ansys/pyfluent/pull/5318>`_

        * - Group session classes in separate package
          - `#5343 <https://github.com/ansys/pyfluent/pull/5343>`_

        * - Modify repo structure.
          - `#5352 <https://github.com/ansys/pyfluent/pull/5352>`_

        * - Rename meshing_workflow, workflow and 2 meshing classes.
          - `#5356 <https://github.com/ansys/pyfluent/pull/5356>`_

        * - Update fields structure.
          - `#5396 <https://github.com/ansys/pyfluent/pull/5396>`_

        * - Codegen output
          - `#5412 <https://github.com/ansys/pyfluent/pull/5412>`_

        * - Create 'diagnostics' section.
          - `#5415 <https://github.com/ansys/pyfluent/pull/5415>`_

        * - Add execution layer.
          - `#5417 <https://github.com/ansys/pyfluent/pull/5417>`_

        * - Update session structure.
          - `#5419 <https://github.com/ansys/pyfluent/pull/5419>`_

        * - Add 'connectivity' layer to top level code.
          - `#5427 <https://github.com/ansys/pyfluent/pull/5427>`_

        * - Move functional reduction to fields.
          - `#5432 <https://github.com/ansys/pyfluent/pull/5432>`_

        * - Update object_model's object hierarchy.
          - `#5434 <https://github.com/ansys/pyfluent/pull/5434>`_

        * - Have 'offline' node in the pyfluent root tree.
          - `#5475 <https://github.com/ansys/pyfluent/pull/5475>`_


`0.42.2 <https://github.com/ansys/pyfluent/releases/tag/v0.42.2>`_ - October 08, 2026
=====================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.42.2
          - `#5450 <https://github.com/ansys/pyfluent/pull/5450>`_


`0.42.0 <https://github.com/ansys/pyfluent/releases/tag/v0.42.0>`_ - August 22, 2026
====================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add 'get_active_command_names' and 'get_active_query_names' methods in named and list objects
          - `#5335 <https://github.com/ansys/pyfluent/pull/5335>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Couple of issues in launch fluent
          - `#4990 <https://github.com/ansys/pyfluent/pull/4990>`_

        * - Restrict rp var creation length.
          - `#5321 <https://github.com/ansys/pyfluent/pull/5321>`_

        * - Deprecation behavior.
          - `#5322 <https://github.com/ansys/pyfluent/pull/5322>`_

        * - Default ui mode.
          - `#5323 <https://github.com/ansys/pyfluent/pull/5323>`_

        * - Issue with interruptible commands on interrupt.
          - `#5339 <https://github.com/ansys/pyfluent/pull/5339>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v 0.42.0
          - `#5340 <https://github.com/ansys/pyfluent/pull/5340>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update CHANGELOG for v0.41.0
          - `#5315 <https://github.com/ansys/pyfluent/pull/5315>`_

        * - Include generated files in the wheelhouse build.
          - `#5331 <https://github.com/ansys/pyfluent/pull/5331>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - 'get_cls' of flobject.
          - `#5320 <https://github.com/ansys/pyfluent/pull/5320>`_

        * - To reduce complexity of few code blocks.
          - `#5329 <https://github.com/ansys/pyfluent/pull/5329>`_

        * - Avoid writing out static-info's hash in settings_v<ver>.py
          - `#5330 <https://github.com/ansys/pyfluent/pull/5330>`_

        * - Clean up imports in tests.
          - `#5332 <https://github.com/ansys/pyfluent/pull/5332>`_

        * - Avoid v0 import when proto v1 is active.
          - `#5336 <https://github.com/ansys/pyfluent/pull/5336>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add testing to confirm that inactive and developer level state are absent.
          - `#5337 <https://github.com/ansys/pyfluent/pull/5337>`_


`0.41.0 <https://github.com/ansys/pyfluent/releases/tag/v0.41.0>`_ - August 06, 2026
====================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Connection over rest
          - `#5015 <https://github.com/ansys/pyfluent/pull/5015>`_

        * - Rest layered
          - `#5220 <https://github.com/ansys/pyfluent/pull/5220>`_

        * - Add features to ApplicationRuntime.
          - `#5243 <https://github.com/ansys/pyfluent/pull/5243>`_

        * - Expr builder
          - `#5252 <https://github.com/ansys/pyfluent/pull/5252>`_

        * - Strongly typed settings schema.
          - `#5287 <https://github.com/ansys/pyfluent/pull/5287>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Boolean to Allowed Strings [skip tests]
          - `#5213 <https://github.com/ansys/pyfluent/pull/5213>`_

        * - Fluent's idle timeout setup.
          - `#5254 <https://github.com/ansys/pyfluent/pull/5254>`_

        * - Typing of some application runtime methods.
          - `#5255 <https://github.com/ansys/pyfluent/pull/5255>`_

        * - Settings nested alias test.
          - `#5258 <https://github.com/ansys/pyfluent/pull/5258>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updated the session file [skip tests]
          - `#5005 <https://github.com/ansys/pyfluent/pull/5005>`_

        * - Docstrings fix 4920
          - `#5230 <https://github.com/ansys/pyfluent/pull/5230>`_

        * - Example axial fan performance curve using fluent parametric [skip tests]
          - `#5238 <https://github.com/ansys/pyfluent/pull/5238>`_

        * - Update script formatting [skip tests]
          - `#5273 <https://github.com/ansys/pyfluent/pull/5273>`_

        * - Minor Update axial_fan_performance_curve_workflow.py [skip tests]
          - `#5275 <https://github.com/ansys/pyfluent/pull/5275>`_

        * - Minor Updates - axial_fan_performance_curve_workflow.py [skip tests]
          - `#5283 <https://github.com/ansys/pyfluent/pull/5283>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors
          - `#5285 <https://github.com/ansys/pyfluent/pull/5285>`_

        * - Update docs w.r.t. grpc refactorings [skip tests]
          - `#5288 <https://github.com/ansys/pyfluent/pull/5288>`_

        * - Connect to fluent user guide [skip tests]
          - `#5290 <https://github.com/ansys/pyfluent/pull/5290>`_

        * - Update thumbnail and fix typos in Axial Fan Performance Curve Workflow [skip tests]
          - `#5292 <https://github.com/ansys/pyfluent/pull/5292>`_

        * - Update .vale.ini configuration to fix doc-style
          - `#5299 <https://github.com/ansys/pyfluent/pull/5299>`_

        * - Update api reference [skip tests]
          - `#5303 <https://github.com/ansys/pyfluent/pull/5303>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump the dependencies group with 4 updates
          - `#5224 <https://github.com/ansys/pyfluent/pull/5224>`_

        * - Bump the actions group with 7 updates
          - `#5225 <https://github.com/ansys/pyfluent/pull/5225>`_

        * - Bump version to v0.41.dev1
          - `#5239 <https://github.com/ansys/pyfluent/pull/5239>`_

        * - Bump the dependencies group with 3 updates
          - `#5301 <https://github.com/ansys/pyfluent/pull/5301>`_

        * - Bump the actions group with 18 updates
          - `#5302 <https://github.com/ansys/pyfluent/pull/5302>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Restructure some grpc services.
          - `#5192 <https://github.com/ansys/pyfluent/pull/5192>`_

        * - Update CHANGELOG for v0.40.0
          - `#5216 <https://github.com/ansys/pyfluent/pull/5216>`_

        * - Refactor Field Data.
          - `#5222 <https://github.com/ansys/pyfluent/pull/5222>`_

        * - Update CHANGELOG for v0.40.1
          - `#5223 <https://github.com/ansys/pyfluent/pull/5223>`_

        * - Restructure object model.
          - `#5232 <https://github.com/ansys/pyfluent/pull/5232>`_

        * - Pin test dependencies relevant to docs and tests.
          - `#5235 <https://github.com/ansys/pyfluent/pull/5235>`_

        * - Remove unused code and data
          - `#5237 <https://github.com/ansys/pyfluent/pull/5237>`_

        * - Update license header via upgrading pre-commit hook.
          - `#5240 <https://github.com/ansys/pyfluent/pull/5240>`_

        * - Update omw to 2.0 from 1.4 for nltk.
          - `#5241 <https://github.com/ansys/pyfluent/pull/5241>`_

        * - Remove temporary upper limit on grpc for PyFluent.
          - `#5244 <https://github.com/ansys/pyfluent/pull/5244>`_

        * - Update CHANGELOG for v0.40.2
          - `#5259 <https://github.com/ansys/pyfluent/pull/5259>`_

        * - Restructure some more grpc services.
          - `#5260 <https://github.com/ansys/pyfluent/pull/5260>`_

        * - Refactor Batch Ops service.
          - `#5262 <https://github.com/ansys/pyfluent/pull/5262>`_

        * - Update monitors service.
          - `#5264 <https://github.com/ansys/pyfluent/pull/5264>`_

        * - Update solution variable
          - `#5265 <https://github.com/ansys/pyfluent/pull/5265>`_

        * - Update CHANGELOG for v0.40.3
          - `#5295 <https://github.com/ansys/pyfluent/pull/5295>`_

        * - Update missing or outdated files
          - `#5300 <https://github.com/ansys/pyfluent/pull/5300>`_

        * - Upgrade vulnerability check version.
          - `#5304 <https://github.com/ansys/pyfluent/pull/5304>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Miscellaneous copilot suggestions on bulk type checking
          - `#5214 <https://github.com/ansys/pyfluent/pull/5214>`_

        * - Avoid deleting server-info file
          - `#5242 <https://github.com/ansys/pyfluent/pull/5242>`_

        * - Timeout loop/ test_exit_fluent
          - `#5261 <https://github.com/ansys/pyfluent/pull/5261>`_

        * - Re-design streaming services.
          - `#5276 <https://github.com/ansys/pyfluent/pull/5276>`_

        * - Clean up grpc services layer
          - `#5281 <https://github.com/ansys/pyfluent/pull/5281>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Catch errors from transcript within the PyConsole test
          - `#5270 <https://github.com/ansys/pyfluent/pull/5270>`_


`0.40.3 <https://github.com/ansys/pyfluent/releases/tag/v0.40.3>`_ - July 31, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.40.3
          - `#5294 <https://github.com/ansys/pyfluent/pull/5294>`_


`0.40.2 <https://github.com/ansys/pyfluent/releases/tag/v0.40.2>`_ - July 14, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.40.2
          - `#5257 <https://github.com/ansys/pyfluent/pull/5257>`_


`0.40.1 <https://github.com/ansys/pyfluent/releases/tag/v0.40.1>`_ - July 01, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.40.1
          - `#5221 <https://github.com/ansys/pyfluent/pull/5221>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update nltk version to fix vulnerability issue.
          - `#5218 <https://github.com/ansys/pyfluent/pull/5218>`_


`0.40.0 <https://github.com/ansys/pyfluent/releases/tag/v0.40.0>`_ - June 29, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Initial bulk of type checking
          - `#4761 <https://github.com/ansys/pyfluent/pull/4761>`_

        * - Add 'get_completer_info' for datamodel.
          - `#5168 <https://github.com/ansys/pyfluent/pull/5168>`_

        * - Update the typing import to the latest release version of the generated code
          - `#5171 <https://github.com/ansys/pyfluent/pull/5171>`_

        * - Include UDS path in connection properties.
          - `#5172 <https://github.com/ansys/pyfluent/pull/5172>`_

        * - Restore service creator
          - `#5173 <https://github.com/ansys/pyfluent/pull/5173>`_

        * - Activate filtering mechanism based on exposure level.
          - `#5204 <https://github.com/ansys/pyfluent/pull/5204>`_

        * - Copy xml data source to temp location
          - `#5210 <https://github.com/ansys/pyfluent/pull/5210>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Name of object in parametric studies example
          - `#5162 <https://github.com/ansys/pyfluent/pull/5162>`_

        * - Remove empty README.md
          - `#5175 <https://github.com/ansys/pyfluent/pull/5175>`_

        * - Update meshing workflow tests.
          - `#5186 <https://github.com/ansys/pyfluent/pull/5186>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updated_README [skips]
          - `#5167 <https://github.com/ansys/pyfluent/pull/5167>`_

        * - Handled the formatting of Cheatsheet [skips]
          - `#5169 <https://github.com/ansys/pyfluent/pull/5169>`_

        * - Add virtual environment steps in installation guides [skip tests]
          - `#5178 <https://github.com/ansys/pyfluent/pull/5178>`_

        * - Add hyperlink to virtual env tutorial page [skip tests]
          - `#5203 <https://github.com/ansys/pyfluent/pull/5203>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump the actions group with 6 updates
          - `#5163 <https://github.com/ansys/pyfluent/pull/5163>`_

        * - Bump the dependencies group with 2 updates
          - `#5164 <https://github.com/ansys/pyfluent/pull/5164>`_

        * - Bump basedpyright from 1.38.0 to 1.39.6 in the dependencies group
          - `#5170 <https://github.com/ansys/pyfluent/pull/5170>`_

        * - Bump version to v0.40.dev1
          - `#5209 <https://github.com/ansys/pyfluent/pull/5209>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Increase start_timeout and link it to Fluent's Idle timeout
          - `#5147 <https://github.com/ansys/pyfluent/pull/5147>`_

        * - Update CHANGELOG for v0.39.0
          - `#5158 <https://github.com/ansys/pyfluent/pull/5158>`_

        * - Update w.r.t. the renamed .proto files.
          - `#5180 <https://github.com/ansys/pyfluent/pull/5180>`_

        * - Update new meshing workflow to enable switching.
          - `#5181 <https://github.com/ansys/pyfluent/pull/5181>`_

        * - Clean up and update text_interface and datamodel.
          - `#5187 <https://github.com/ansys/pyfluent/pull/5187>`_

        * - Separate out Scalar and Vector Variable Descriptors.
          - `#5190 <https://github.com/ansys/pyfluent/pull/5190>`_

        * - Update CHANGELOG for v0.39.1
          - `#5197 <https://github.com/ansys/pyfluent/pull/5197>`_

        * - Datamodel -> object model.
          - `#5200 <https://github.com/ansys/pyfluent/pull/5200>`_

        * - Deploy release docs only when a tag is pushed [skip tests]
          - `#5205 <https://github.com/ansys/pyfluent/pull/5205>`_

        * - Update missing or outdated files
          - `#5206 <https://github.com/ansys/pyfluent/pull/5206>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add test for sequence
          - `#4868 <https://github.com/ansys/pyfluent/pull/4868>`_

        * - Add pyconsole test
          - `#5177 <https://github.com/ansys/pyfluent/pull/5177>`_


`0.39.1 <https://github.com/ansys/pyfluent/releases/tag/v0.39.1>`_ - June 17, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Patch v0.39.1 to update ci to release without testing.
          - `#5196 <https://github.com/ansys/pyfluent/pull/5196>`_


`0.39.1 <https://github.com/ansys/pyfluent/releases/tag/v0.39.1>`_ - June 16, 2026
==================================================================================

.. tab-set::


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.39.1
          - `#5193 <https://github.com/ansys/pyfluent/pull/5193>`_


`0.39.0 <https://github.com/ansys/pyfluent/releases/tag/v0.39.0>`_ - May 27, 2026
=================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add VariableDescriptor support to field data interfaces
          - `#4938 <https://github.com/ansys/pyfluent/pull/4938>`_

        * - Keep record of Fluent sessions
          - `#5010 <https://github.com/ansys/pyfluent/pull/5010>`_

        * - Add exposure level to settings objects.
          - `#5028 <https://github.com/ansys/pyfluent/pull/5028>`_

        * - Update client code w.r.t. grpc v1 updates.
          - `#5062 <https://github.com/ansys/pyfluent/pull/5062>`_

        * - Update Client code w.r.t. updated datamodel grpc service.
          - `#5067 <https://github.com/ansys/pyfluent/pull/5067>`_

        * - Update monitor wrt grpc v1
          - `#5071 <https://github.com/ansys/pyfluent/pull/5071>`_

        * - Have new github issue template.
          - `#5091 <https://github.com/ansys/pyfluent/pull/5091>`_

        * - Support aliased paths in builtin settingsgen
          - `#5124 <https://github.com/ansys/pyfluent/pull/5124>`_


  .. tab-item:: Changed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Use clearer builtin settings command class names `ReadCaseAndData` and `WriteCaseAndData`, while keeping `ReadCaseData` and `WriteCaseData` as deprecated aliases.
          - `#4642 <https://github.com/ansys/pyfluent/pull/4642>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Replace top-level package proxy imports with direct module imports
          - `#4972 <https://github.com/ansys/pyfluent/pull/4972>`_

        * - Fixed the sentence case [skip tests]
          - `#4993 <https://github.com/ansys/pyfluent/pull/4993>`_

        * - Support vector units assignment.
          - `#5008 <https://github.com/ansys/pyfluent/pull/5008>`_

        * - Failing tests due to rencent 27R1 image.
          - `#5057 <https://github.com/ansys/pyfluent/pull/5057>`_

        * - Autoscale images in modelling solidification example [skip tests]
          - `#5072 <https://github.com/ansys/pyfluent/pull/5072>`_

        * - Reactivating failing tests.
          - `#5078 <https://github.com/ansys/pyfluent/pull/5078>`_

        * - Setting string values to rp vars.
          - `#5079 <https://github.com/ansys/pyfluent/pull/5079>`_

        * - Correct the launch timeout environment variable
          - `#5088 <https://github.com/ansys/pyfluent/pull/5088>`_

        * - List and list_properties for named objects.
          - `#5126 <https://github.com/ansys/pyfluent/pull/5126>`_

        * - Avoid command-argument RPCs in destructors during shutdown by adding finalizer-based cleanup
          - `#5127 <https://github.com/ansys/pyfluent/pull/5127>`_

        * - Behavior issues with command/query objects in flobject.py
          - `#5140 <https://github.com/ansys/pyfluent/pull/5140>`_

        * - Update ansys-units version
          - `#5155 <https://github.com/ansys/pyfluent/pull/5155>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump the dependencies group across 1 directory with 10 updates
          - `#4966 <https://github.com/ansys/pyfluent/pull/4966>`_

        * - Bump the actions group across 1 directory with 9 updates
          - `#4967 <https://github.com/ansys/pyfluent/pull/4967>`_

        * - Bump the actions group with 5 updates
          - `#5021 <https://github.com/ansys/pyfluent/pull/5021>`_

        * - Bump the dependencies group with 3 updates
          - `#5040 <https://github.com/ansys/pyfluent/pull/5040>`_

        * - Bump pyfakefs from 5.10.1 to 6.1.6
          - `#5041 <https://github.com/ansys/pyfluent/pull/5041>`_

        * - Bump the dependencies group with 6 updates
          - `#5103 <https://github.com/ansys/pyfluent/pull/5103>`_

        * - Update flit requirement from >=3.10.1 to >=3.12.0
          - `#5104 <https://github.com/ansys/pyfluent/pull/5104>`_

        * - Bump the actions group with 8 updates
          - `#5105 <https://github.com/ansys/pyfluent/pull/5105>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Ensure builtin settings classes are well named
          - `#4991 <https://github.com/ansys/pyfluent/pull/4991>`_

        * - Added the test for the preprocessing doc
          - `#5002 <https://github.com/ansys/pyfluent/pull/5002>`_

        * - File Session.
          - `#5054 <https://github.com/ansys/pyfluent/pull/5054>`_

        * - Disable code owners  [skip tests]
          - `#5133 <https://github.com/ansys/pyfluent/pull/5133>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update deprecated_apis table [skip tests]
          - `#4997 <https://github.com/ansys/pyfluent/pull/4997>`_

        * - Add docstrings for Field Requests.
          - `#4999 <https://github.com/ansys/pyfluent/pull/4999>`_

        * - Add posting issues guidance [skip tests]
          - `#5089 <https://github.com/ansys/pyfluent/pull/5089>`_

        * - Patch contributing docs [skip tests]
          - `#5115 <https://github.com/ansys/pyfluent/pull/5115>`_

        * - Update datamodel docgen.
          - `#5116 <https://github.com/ansys/pyfluent/pull/5116>`_

        * - Updated issue posting guidelines. [skip tests]
          - `#5154 <https://github.com/ansys/pyfluent/pull/5154>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update missing or outdated files
          - `#4674 <https://github.com/ansys/pyfluent/pull/4674>`_

        * - Update CHANGELOG for v0.38.dev5
          - `#4860 <https://github.com/ansys/pyfluent/pull/4860>`_

        * - Use build artifact in release testing job
          - `#4978 <https://github.com/ansys/pyfluent/pull/4978>`_

        * - Update CHANGELOG for v0.39.dev0
          - `#4979 <https://github.com/ansys/pyfluent/pull/4979>`_

        * - Update lunar_lander_thermal.py to use newer syntax for auto_save
          - `#4984 <https://github.com/ansys/pyfluent/pull/4984>`_

        * - Update CI to include support for python 3.14
          - `#4987 <https://github.com/ansys/pyfluent/pull/4987>`_

        * - Update ansys-units version 0.11.0
          - `#5000 <https://github.com/ansys/pyfluent/pull/5000>`_

        * - Update CHANGELOG for v0.38.1
          - `#5007 <https://github.com/ansys/pyfluent/pull/5007>`_

        * - Update error handling of unsupported FluentVersions in get_fluent_version.
          - `#5012 <https://github.com/ansys/pyfluent/pull/5012>`_

        * - Update zones handling in pathlines data
          - `#5025 <https://github.com/ansys/pyfluent/pull/5025>`_

        * - Enhance FileSession batching reliability and error clarity
          - `#5061 <https://github.com/ansys/pyfluent/pull/5061>`_

        * - Update license metadata in pyproject.toml
          - `#5068 <https://github.com/ansys/pyfluent/pull/5068>`_

        * - Update new issue creation template in repository [skip tests]
          - `#5097 <https://github.com/ansys/pyfluent/pull/5097>`_

        * - Remove get_specs.
          - `#5102 <https://github.com/ansys/pyfluent/pull/5102>`_

        * - Update SVAR docs.
          - `#5106 <https://github.com/ansys/pyfluent/pull/5106>`_

        * - Clean up test markers
          - `#5107 <https://github.com/ansys/pyfluent/pull/5107>`_

        * - Update clients w.r.t. grpc v1 updates.
          - `#5114 <https://github.com/ansys/pyfluent/pull/5114>`_

        * - Update release ci.
          - `#5122 <https://github.com/ansys/pyfluent/pull/5122>`_

        * - Properly handle typos or errors in naming tasks.
          - `#5135 <https://github.com/ansys/pyfluent/pull/5135>`_

        * - Revert temporary fix for blocking get_attrs for Action items.
          - `#5149 <https://github.com/ansys/pyfluent/pull/5149>`_

        * - Weight not to be a property of Reduction.
          - `#5153 <https://github.com/ansys/pyfluent/pull/5153>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Activate test_accessor_methods_on_settings_objects
          - `#5018 <https://github.com/ansys/pyfluent/pull/5018>`_

        * - Update failing nightly dev test w.r.t. the latest 27R1 image.
          - `#5022 <https://github.com/ansys/pyfluent/pull/5022>`_

        * - Skip test_py_query
          - `#5052 <https://github.com/ansys/pyfluent/pull/5052>`_

        * - Test command return types at flobject level
          - `#5090 <https://github.com/ansys/pyfluent/pull/5090>`_

        * - Parameter workspace in settings
          - `#5150 <https://github.com/ansys/pyfluent/pull/5150>`_


`0.38.1 <https://github.com/ansys/pyfluent/releases/tag/v0.38.1>`_ - March 23, 2026
`0.38.dev5 <https://github.com/ansys/pyfluent/releases/tag/v0.38.dev5>`_ - January 27, 2026

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Dimensional check for pim not supporting ints
          - `#4790 <https://github.com/ansys/pyfluent/pull/4790>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.38.dev5
          - `#4858 <https://github.com/ansys/pyfluent/pull/4858>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Upgrade cheat sheet. [skip tests]
          - `#4640 <https://github.com/ansys/pyfluent/pull/4640>`_

        * - Update Meshing workflow's api docs.
          - `#4835 <https://github.com/ansys/pyfluent/pull/4835>`_

        * - Update radiation headlamp example due to no backwards compatibility of reference_direction [skip tests]
          - `#4843 <https://github.com/ansys/pyfluent/pull/4843>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update CHANGELOG for v0.38.dev3
          - `#4821 <https://github.com/ansys/pyfluent/pull/4821>`_

        * - Update CHANGELOG for v0.38.dev4
          - `#4847 <https://github.com/ansys/pyfluent/pull/4847>`_

        * - Change ansys-units range
          - `#4853 <https://github.com/ansys/pyfluent/pull/4853>`_


`0.38.dev4 <https://github.com/ansys/pyfluent/releases/tag/v0.38.dev4>`_ - January 22, 2026
`0.38.dev3 <https://github.com/ansys/pyfluent/releases/tag/v0.38.dev3>`_ - January 19, 2026
`0.39.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.39.dev0>`_ - March 06, 2026

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Document supported patch versions of Fluent for gRPC connection.
          - `#4995 <https://github.com/ansys/pyfluent/pull/4995>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version 0.38.1
          - `#5003 <https://github.com/ansys/pyfluent/pull/5003>`_


`0.38.0 <https://github.com/ansys/pyfluent/releases/tag/v0.38.0>`_ - March 06, 2026
===================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Create RP Vars.
          - `#4958 <https://github.com/ansys/pyfluent/pull/4958>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Rename in updated meshing workflow.
          - `#4955 <https://github.com/ansys/pyfluent/pull/4955>`_

        * - Typo issue with enhanced meshing workflow + fixed nightly test run
          - `#4968 <https://github.com/ansys/pyfluent/pull/4968>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version to v0.38.0
          - `#4974 <https://github.com/ansys/pyfluent/pull/4974>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Exposure & User guide of using context manager
          - `#4921 <https://github.com/ansys/pyfluent/pull/4921>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add gpu folder to container [skip tests]
          - `#4936 <https://github.com/ansys/pyfluent/pull/4936>`_

        * - Clarify pyfluent version compatibility statement
          - `#4943 <https://github.com/ansys/pyfluent/pull/4943>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors
          - `#4950 <https://github.com/ansys/pyfluent/pull/4950>`_

        * - Update new meshing workflow docs [skip tests]
          - `#4951 <https://github.com/ansys/pyfluent/pull/4951>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update bandit checks
          - `#4916 <https://github.com/ansys/pyfluent/pull/4916>`_

        * - Update CHANGELOG for v0.38.dev6
          - `#4942 <https://github.com/ansys/pyfluent/pull/4942>`_


`0.38.dev6 <https://github.com/ansys/pyfluent/releases/tag/v0.38.dev6>`_ - February 19, 2026
============================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updated the dependabot.yml file
          - `#4762 <https://github.com/ansys/pyfluent/pull/4762>`_

        * - Dimensional check for pim not supporting ints
          - `#4790 <https://github.com/ansys/pyfluent/pull/4790>`_

        * - Remove insecure options
          - `#4867 <https://github.com/ansys/pyfluent/pull/4867>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump pytest from 8.4.2 to 9.0.1
          - `#4679 <https://github.com/ansys/pyfluent/pull/4679>`_

        * - Bump version to v0.38.dev5
          - `#4858 <https://github.com/ansys/pyfluent/pull/4858>`_

        * - Bump version to v0.38.dev6
          - `#4934 <https://github.com/ansys/pyfluent/pull/4934>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Upgrade cheat sheet. [skip tests]
          - `#4640 <https://github.com/ansys/pyfluent/pull/4640>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors
          - `#4732 <https://github.com/ansys/pyfluent/pull/4732>`_

        * - Update Meshing workflow's api docs.
          - `#4835 <https://github.com/ansys/pyfluent/pull/4835>`_

        * - Update radiation headlamp example due to no backwards compatibility of reference_direction [skip tests]
          - `#4843 <https://github.com/ansys/pyfluent/pull/4843>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update PyFluent to be compatible with Fluent 27.1
          - `#4814 <https://github.com/ansys/pyfluent/pull/4814>`_

        * - Update CHANGELOG for v0.38.dev3
          - `#4821 <https://github.com/ansys/pyfluent/pull/4821>`_

        * - Update CHANGELOG for v0.38.dev4
          - `#4847 <https://github.com/ansys/pyfluent/pull/4847>`_

        * - Change ansys-units range
          - `#4853 <https://github.com/ansys/pyfluent/pull/4853>`_

        * - Include 'api_help_text' in documentation.
          - `#4873 <https://github.com/ansys/pyfluent/pull/4873>`_

        * - Update existing instance of \"pyfluent.EXAMPLES_PATH\" and \"source_terms\"
          - `#4874 <https://github.com/ansys/pyfluent/pull/4874>`_

        * - Potential fix for CI caching by disabling generation of .pyc files [skip tests]
          - `#4880 <https://github.com/ansys/pyfluent/pull/4880>`_

        * - Disable label-syncer [skip tests]
          - `#4886 <https://github.com/ansys/pyfluent/pull/4886>`_

        * - Update CHANGELOG for v0.37.2
          - `#4889 <https://github.com/ansys/pyfluent/pull/4889>`_

        * - Update 27.1 stable image.
          - `#4890 <https://github.com/ansys/pyfluent/pull/4890>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Standardize test skip reasons across test suite
          - `#4888 <https://github.com/ansys/pyfluent/pull/4888>`_


`0.37.2 <https://github.com/ansys/pyfluent/releases/tag/v0.37.2>`_ - February 04, 2026
======================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Pop up window for launch fluent.
          - `#4670 <https://github.com/ansys/pyfluent/pull/4670>`_


`0.37.1 <https://github.com/ansys/pyfluent/releases/tag/v0.37.1>`_ - December 09, 2025
======================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Minor improvements of the gRPC feature
          - `#4660 <https://github.com/ansys/pyfluent/pull/4660>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Pop up window for launch fluent.
          - `#4670 <https://github.com/ansys/pyfluent/pull/4670>`_

        * - From_install
          - `#4689 <https://github.com/ansys/pyfluent/pull/4689>`_

        * - Always show the gRPC warning
          - `#4712 <https://github.com/ansys/pyfluent/pull/4712>`_

        * - Cherry-picked changes to include in version 0.37.1
          - `#4716 <https://github.com/ansys/pyfluent/pull/4716>`_


`0.37.0 <https://github.com/ansys/pyfluent/releases/tag/v0.37.0>`_ - November 26, 2025
======================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Secure gRPC options
          - `#24 <https://github.com/ansys/pyfluent/pull/24>`_

        * - Raise exception on read-only command execution
          - `#4619 <https://github.com/ansys/pyfluent/pull/4619>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Support insecure mode while launching container
          - `#14 <https://github.com/ansys/pyfluent/pull/14>`_

        * - Use latest units package
          - `#4624 <https://github.com/ansys/pyfluent/pull/4624>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump version 0.35.1
          - `#16 <https://github.com/ansys/pyfluent/pull/16>`_

        * - Bump the dependencies group with 4 updates
          - `#4577 <https://github.com/ansys/pyfluent/pull/4577>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Example on battery pack [skip tests]
          - `#4596 <https://github.com/ansys/pyfluent/pull/4596>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors
          - `#4612 <https://github.com/ansys/pyfluent/pull/4612>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update CHANGELOG for v0.36.dev1
          - `#4623 <https://github.com/ansys/pyfluent/pull/4623>`_


`0.36.dev1 <https://github.com/ansys/pyfluent/releases/tag/v0.36.dev1>`_ - November 18, 2025
============================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Implement named-object commands using root-level commands
          - `#4398 <https://github.com/ansys/pyfluent/pull/4398>`_

        * - PathLike support throughout
          - `#4558 <https://github.com/ansys/pyfluent/pull/4558>`_

        * - Log from container when health-check fails
          - `#4599 <https://github.com/ansys/pyfluent/pull/4599>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - SettingsBase.__call__ should also set state if any argument is passed.
          - `#4551 <https://github.com/ansys/pyfluent/pull/4551>`_

        * - Updated field_info to handle deprecated warnings.
          - `#4559 <https://github.com/ansys/pyfluent/pull/4559>`_

        * - Set-state via call
          - `#4567 <https://github.com/ansys/pyfluent/pull/4567>`_

        * - 'wait_process_finished' in sessions.
          - `#4572 <https://github.com/ansys/pyfluent/pull/4572>`_

        * - Update get_si_unit_for_fluent_quantity and from_container
          - `#4573 <https://github.com/ansys/pyfluent/pull/4573>`_

        * - Nightly dev test due to updates in 'wait_for_process_finished'.
          - `#4575 <https://github.com/ansys/pyfluent/pull/4575>`_

        * - Fixed link to non-existent forum with link to actual forum [skip tests]
          - `#4585 <https://github.com/ansys/pyfluent/pull/4585>`_

        * - From_pim ignoring non-Dimension dimensions
          - `#4610 <https://github.com/ansys/pyfluent/pull/4610>`_

        * - Fix the slurm-launcher hang by closing stdout after reading
          - `#4611 <https://github.com/ansys/pyfluent/pull/4611>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump the actions group with 5 updates
          - `#4576 <https://github.com/ansys/pyfluent/pull/4576>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update deprecate arguments.
          - `#4553 <https://github.com/ansys/pyfluent/pull/4553>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Added example on one way fsi [skip tests]
          - `#4407 <https://github.com/ansys/pyfluent/pull/4407>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors
          - `#4485 <https://github.com/ansys/pyfluent/pull/4485>`_

        * - Added example on transient compressible flow
          - `#4504 <https://github.com/ansys/pyfluent/pull/4504>`_

        * - Example on Flow Through Porous Media - Catalytic Converter [skip tests]
          - `#4506 <https://github.com/ansys/pyfluent/pull/4506>`_

        * - Update \`\`CONTRIBUTORS.md\`\` with the latest contributors [skip tests]
          - `#4578 <https://github.com/ansys/pyfluent/pull/4578>`_

        * - Correct a typo from_local_install [skip tests]
          - `#4583 <https://github.com/ansys/pyfluent/pull/4583>`_

        * - Example on modeling solidification  [skip tests]
          - `#4584 <https://github.com/ansys/pyfluent/pull/4584>`_

        * - Example on Electrolysis Modeling of Proton Exchange Membrane El…  [skip tests]
          - `#4587 <https://github.com/ansys/pyfluent/pull/4587>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Teams notifications [skip tests]
          - `#4547 <https://github.com/ansys/pyfluent/pull/4547>`_

        * - Update CHANGELOG for v0.36.dev0
          - `#4549 <https://github.com/ansys/pyfluent/pull/4549>`_

        * - Fix notifications [skip tests]
          - `#4560 <https://github.com/ansys/pyfluent/pull/4560>`_

        * - Notify only when job fails
          - `#4561 <https://github.com/ansys/pyfluent/pull/4561>`_, `#4562 <https://github.com/ansys/pyfluent/pull/4562>`_

        * - Fail the whole nightly job at the end if the testing step has failed [skip tests]
          - `#4564 <https://github.com/ansys/pyfluent/pull/4564>`_

        * - Update 2d field data test.
          - `#4568 <https://github.com/ansys/pyfluent/pull/4568>`_

        * - Update text for 'BetaFeaturesNotEnabled' exception.
          - `#4581 <https://github.com/ansys/pyfluent/pull/4581>`_

        * - Rename and clean up internal datamodel service classes.
          - `#4590 <https://github.com/ansys/pyfluent/pull/4590>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add test to check PyFluent launched PyConsole by default.
          - `#4371 <https://github.com/ansys/pyfluent/pull/4371>`_

        * - Fix tests which are failing in the latest nightly [skip tests]
          - `#4565 <https://github.com/ansys/pyfluent/pull/4565>`_


`0.36.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.36.dev0>`_ - October 10, 2025
===========================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updates for the client side dm-api.
          - `#3748 <https://github.com/ansys/pyfluent/pull/3748>`_

        * - Interactive settings UI.
          - `#4374 <https://github.com/ansys/pyfluent/pull/4374>`_

        * - Support named expressions as input to reductions functions.
          - `#4536 <https://github.com/ansys/pyfluent/pull/4536>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Textual type in flobject.
          - `#4382 <https://github.com/ansys/pyfluent/pull/4382>`_

        * - Filename argument handling in single battery cell workflow
          - `#4441 <https://github.com/ansys/pyfluent/pull/4441>`_

        * - Add `sphinx_design` to fix changelog rendering
          - `#4468 <https://github.com/ansys/pyfluent/pull/4468>`_

        * - Flake8 change needed for release [skip tests]
          - `#4470 <https://github.com/ansys/pyfluent/pull/4470>`_

        * - Chown server-info file by client user in compose mode
          - `#4483 <https://github.com/ansys/pyfluent/pull/4483>`_

        * - Chown server-info file by client user in compose mode - alt fix
          - `#4484 <https://github.com/ansys/pyfluent/pull/4484>`_

        * - Ansys Lab authentication
          - `#4503 <https://github.com/ansys/pyfluent/pull/4503>`_

        * - Implement migration adapter check for textual settings parameters.
          - `#4515 <https://github.com/ansys/pyfluent/pull/4515>`_

        * - Update exception type for scheme call
          - `#4518 <https://github.com/ansys/pyfluent/pull/4518>`_

        * - Fix env var name and run nightly in serial
          - `#4529 <https://github.com/ansys/pyfluent/pull/4529>`_

        * - Meshing tests.
          - `#4530 <https://github.com/ansys/pyfluent/pull/4530>`_

        * - Update datamodel triplet mapping
          - `#4534 <https://github.com/ansys/pyfluent/pull/4534>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update nightly dev doc ci.
          - `#4381 <https://github.com/ansys/pyfluent/pull/4381>`_

        * - Remove multiple download jobs during release jobs.
          - `#4428 <https://github.com/ansys/pyfluent/pull/4428>`_

        * - Bump the dependencies group with 5 updates
          - `#4431 <https://github.com/ansys/pyfluent/pull/4431>`_, `#4509 <https://github.com/ansys/pyfluent/pull/4509>`_

        * - Bump the actions group with 3 updates
          - `#4432 <https://github.com/ansys/pyfluent/pull/4432>`_

        * - Bump pypa/gh-action-pypi-publish from 1.12.4 to 1.13.0 in /.github/workflows
          - `#4443 <https://github.com/ansys/pyfluent/pull/4443>`_

        * - Bump the actions group with 4 updates
          - `#4508 <https://github.com/ansys/pyfluent/pull/4508>`_

        * - Bump pytest-cov from 6.2.1 to 7.0.0
          - `#4510 <https://github.com/ansys/pyfluent/pull/4510>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``html_context`` with PyAnsys tags
          - `#4412 <https://github.com/ansys/pyfluent/pull/4412>`_

        * - Example on the steady vortex dynamics
          - `#4452 <https://github.com/ansys/pyfluent/pull/4452>`_

        * - Update ReadME
          - `#4477 <https://github.com/ansys/pyfluent/pull/4477>`_

        * - Update Field data queries [skip tests]
          - `#4478 <https://github.com/ansys/pyfluent/pull/4478>`_

        * - Fixed a typo in example [skip tests]
          - `#4486 <https://github.com/ansys/pyfluent/pull/4486>`_

        * - Corrected a typo in Ablation example [skip tests]
          - `#4494 <https://github.com/ansys/pyfluent/pull/4494>`_

        * - Document a known limitation [skip tests]
          - `#4520 <https://github.com/ansys/pyfluent/pull/4520>`_

        * - Update new style settings docs [skip tests]
          - `#4531 <https://github.com/ansys/pyfluent/pull/4531>`_

        * - Update ui_mode doc [skip tests]
          - `#4533 <https://github.com/ansys/pyfluent/pull/4533>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update example data branch name to main
          - `#4455 <https://github.com/ansys/pyfluent/pull/4455>`_

        * - Added backwards compatibility for solution_variable_name.
          - `#4456 <https://github.com/ansys/pyfluent/pull/4456>`_

        * - Update CHANGELOG for v0.35.0
          - `#4459 <https://github.com/ansys/pyfluent/pull/4459>`_

        * - Do not run release testing for dev release [skip tests]
          - `#4473 <https://github.com/ansys/pyfluent/pull/4473>`_

        * - Update CODEOWNERS [skip tests]
          - `#4479 <https://github.com/ansys/pyfluent/pull/4479>`_

        * - Update ansys-units version
          - `#4514 <https://github.com/ansys/pyfluent/pull/4514>`_

        * - Upgrade ansys-units version to fix numpy version issue.
          - `#4517 <https://github.com/ansys/pyfluent/pull/4517>`_

        * - Add a PR template [skip tests]
          - `#4523 <https://github.com/ansys/pyfluent/pull/4523>`_

        * - Correct some typos in repo.
          - `#4535 <https://github.com/ansys/pyfluent/pull/4535>`_

        * - Add security action in CI [skip tests]
          - `#4537 <https://github.com/ansys/pyfluent/pull/4537>`_

        * - Update release job [skip tests]
          - `#4545 <https://github.com/ansys/pyfluent/pull/4545>`_

        * - Update release step [skip tests]
          - `#4548 <https://github.com/ansys/pyfluent/pull/4548>`_


`0.35.0 <https://github.com/ansys/pyfluent/releases/tag/v0.35.0>`_ - September 09, 2025
=======================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Add _has_migration_adapter bool to flobject classes
          - `#4397 <https://github.com/ansys/pyfluent/pull/4397>`_

        * - Enable Fluent's automatic transcript
          - `#4426 <https://github.com/ansys/pyfluent/pull/4426>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Some config and env var cleanup
          - `#4380 <https://github.com/ansys/pyfluent/pull/4380>`_

        * - Resolve examples workflow issues [skip tests]
          - `#4433 <https://github.com/ansys/pyfluent/pull/4433>`_

        * - Disabled single battery cell simulation ui option
          - `#4436 <https://github.com/ansys/pyfluent/pull/4436>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``CONTRIBUTORS.md`` with the latest contributors [skip tests]
          - `#4403 <https://github.com/ansys/pyfluent/pull/4403>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update CHANGELOG for v0.35.dev1
          - `#4424 <https://github.com/ansys/pyfluent/pull/4424>`_

        * - Add deprecation warning for Transaction.
          - `#4427 <https://github.com/ansys/pyfluent/pull/4427>`_

        * - Update modelling cavitation example to get rid of deprecated code.
          - `#4429 <https://github.com/ansys/pyfluent/pull/4429>`_

        * - Move Field data streaming to service creator.
          - `#4447 <https://github.com/ansys/pyfluent/pull/4447>`_

        * - Fix release [skip tests]
          - `#4457 <https://github.com/ansys/pyfluent/pull/4457>`_


`0.35.dev1 <https://github.com/ansys/pyfluent/releases/tag/v0.35.dev1>`_ - August 28, 2025
==========================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Save API object names based on session type
          - `#4417 <https://github.com/ansys/pyfluent/pull/4417>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Turn on automatic transcript while running codegen
          - `#4390 <https://github.com/ansys/pyfluent/pull/4390>`_

        * - Raise the underlying urlerror while downloading example file
          - `#4396 <https://github.com/ansys/pyfluent/pull/4396>`_

        * - Fix test_docker_compose
          - `#4399 <https://github.com/ansys/pyfluent/pull/4399>`_

        * - Skip paths which are not supported in the current Fluent version in builtin_settingsgen
          - `#4404 <https://github.com/ansys/pyfluent/pull/4404>`_

        * - Add config to disable monitor refresh on solution initialization
          - `#4411 <https://github.com/ansys/pyfluent/pull/4411>`_

        * - Create parent directory for server-info file
          - `#4415 <https://github.com/ansys/pyfluent/pull/4415>`_

        * - Release CI [skip tests]
          - `#4423 <https://github.com/ansys/pyfluent/pull/4423>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update release CI to use trusted publishers.
          - `#4332 <https://github.com/ansys/pyfluent/pull/4332>`_

        * - Bump the dependencies group with 4 updates
          - `#4336 <https://github.com/ansys/pyfluent/pull/4336>`_

        * - Fix release CI to use nightly dev tests again.
          - `#4373 <https://github.com/ansys/pyfluent/pull/4373>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Added example on the battery cell simulation.
          - `#4361 <https://github.com/ansys/pyfluent/pull/4361>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Extract allowed values
          - `#4342 <https://github.com/ansys/pyfluent/pull/4342>`_

        * - Update CHANGELOG for v0.35.dev0 [skip tests]
          - `#4372 <https://github.com/ansys/pyfluent/pull/4372>`_

        * - Show action status badge from the main branch [skip tests]
          - `#4408 <https://github.com/ansys/pyfluent/pull/4408>`_


`0.35.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.35.dev0>`_ - August 12, 2025
==========================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Replace compose env vars with parameters
          - `#4284 <https://github.com/ansys/pyfluent/pull/4284>`_

        * - Config
          - `#4313 <https://github.com/ansys/pyfluent/pull/4313>`_

        * - Added a method to print all configs and added typehints
          - `#4329 <https://github.com/ansys/pyfluent/pull/4329>`_

        * - Expose both object and method classes for builtin commands
          - `#4340 <https://github.com/ansys/pyfluent/pull/4340>`_

        * - File handling for Ansys Notebook
          - `#4349 <https://github.com/ansys/pyfluent/pull/4349>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Issue with 'wait_process_finished'
          - `#4309 <https://github.com/ansys/pyfluent/pull/4309>`_

        * - Remove 'plot_set_name' and 'report_name' from event streaming.
          - `#4310 <https://github.com/ansys/pyfluent/pull/4310>`_

        * - Ui_mode key error in Ansys lab
          - `#4319 <https://github.com/ansys/pyfluent/pull/4319>`_

        * - Unavailable field data for some surfaces.
          - `#4345 <https://github.com/ansys/pyfluent/pull/4345>`_

        * - Remove string check of error message.
          - `#4355 <https://github.com/ansys/pyfluent/pull/4355>`_

        * - Respect user-provided directory in Ansys Notebook
          - `#4358 <https://github.com/ansys/pyfluent/pull/4358>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Set default version to latest release and use max grpc limit
          - `#4327 <https://github.com/ansys/pyfluent/pull/4327>`_

        * - Update search API results handling
          - `#4333 <https://github.com/ansys/pyfluent/pull/4333>`_

        * - Add ui_mode and dry_run for PIM launcher
          - `#4338 <https://github.com/ansys/pyfluent/pull/4338>`_

        * - Fix codespell issue causing action failures
          - `#4348 <https://github.com/ansys/pyfluent/pull/4348>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Api reference and docker image name update [skip tests]
          - `#4307 <https://github.com/ansys/pyfluent/pull/4307>`_

        * - Update a setting radiation headlamp [skip tests]
          - `#4334 <https://github.com/ansys/pyfluent/pull/4334>`_

        * - Overview and Decision Guide for Field Data vs Solution Variable Data APIs [skip tests]
          - `#4352 <https://github.com/ansys/pyfluent/pull/4352>`_

        * - Fix scheme_eval docs [skip tests]
          - `#4362 <https://github.com/ansys/pyfluent/pull/4362>`_

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#4365 <https://github.com/ansys/pyfluent/pull/4365>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Use the stable image id in pr ci
          - `#4305 <https://github.com/ansys/pyfluent/pull/4305>`_

        * - Update changelog for v0.34.0
          - `#4308 <https://github.com/ansys/pyfluent/pull/4308>`_

        * - Fix Fluent journal run CI for the latest image path change
          - `#4323 <https://github.com/ansys/pyfluent/pull/4323>`_

        * - Minor update to Makefile to clean the example directory.
          - `#4354 <https://github.com/ansys/pyfluent/pull/4354>`_


`0.34.0 <https://github.com/ansys/pyfluent/releases/tag/v0.34.0>`_ - July 23, 2025
==================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - beta features access
          - `#4153 <https://github.com/ansys/pyfluent/pull/4153>`_

        * - Set string settings with allowed values via string constants
          - `#4190 <https://github.com/ansys/pyfluent/pull/4190>`_

        * - Support passing objects to surfaces in field data.
          - `#4228 <https://github.com/ansys/pyfluent/pull/4228>`_

        * - add settings named objects
          - `#4232 <https://github.com/ansys/pyfluent/pull/4232>`_

        * - Get raw value for faces connectivity data.
          - `#4244 <https://github.com/ansys/pyfluent/pull/4244>`_

        * - Raise the attribute error with a correct message
          - `#4256 <https://github.com/ansys/pyfluent/pull/4256>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - container timeout issue and new environment variables
          - `#4171 <https://github.com/ansys/pyfluent/pull/4171>`_

        * - parameters list() tests
          - `#4215 <https://github.com/ansys/pyfluent/pull/4215>`_

        * - interior zones are inactive in the latest Fluent image
          - `#4217 <https://github.com/ansys/pyfluent/pull/4217>`_

        * - Remove a runtime attribute query for argument-aliases
          - `#4241 <https://github.com/ansys/pyfluent/pull/4241>`_

        * - Remove redundant children from search results
          - `#4258 <https://github.com/ansys/pyfluent/pull/4258>`_

        * - Check localhost for grpc connection before other ips
          - `#4274 <https://github.com/ansys/pyfluent/pull/4274>`_

        * - Builtin commands should execute the command without any additional call.
          - `#4285 <https://github.com/ansys/pyfluent/pull/4285>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - bump the dependencies group with 5 updates
          - `#4230 <https://github.com/ansys/pyfluent/pull/4230>`_

        * - Bump ansys/actions from 9.0 to 10.0 in the actions group
          - `#4231 <https://github.com/ansys/pyfluent/pull/4231>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - get_completer_info implementation based on Python's inspect module
          - `#4214 <https://github.com/ansys/pyfluent/pull/4214>`_

        * - Transaction -> batch
          - `#4270 <https://github.com/ansys/pyfluent/pull/4270>`_

        * - Rename copy_docker_files.py
          - `#4278 <https://github.com/ansys/pyfluent/pull/4278>`_

        * - Update allowed_values interface for field_data.
          - `#4286 <https://github.com/ansys/pyfluent/pull/4286>`_

        * - Deprecate fieldinfo.
          - `#4287 <https://github.com/ansys/pyfluent/pull/4287>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#4221 <https://github.com/ansys/pyfluent/pull/4221>`_

        * - make homepage more appealing
          - `#4223 <https://github.com/ansys/pyfluent/pull/4223>`_

        * - Add podman usage examples and documentation improvements [skip tests]
          - `#4224 <https://github.com/ansys/pyfluent/pull/4224>`_

        * - Fix search box [skip tests]
          - `#4226 <https://github.com/ansys/pyfluent/pull/4226>`_

        * - Clarify usage of recent launch methods [skip tests]
          - `#4248 <https://github.com/ansys/pyfluent/pull/4248>`_

        * - Update user-facing beta feature docs [skip tests]
          - `#4254 <https://github.com/ansys/pyfluent/pull/4254>`_

        * - Update outdated field_info docs [skip tests]
          - `#4257 <https://github.com/ansys/pyfluent/pull/4257>`_

        * - Update search results [skip tests]
          - `#4266 <https://github.com/ansys/pyfluent/pull/4266>`_

        * - Improve meshing field help text [skip tests]
          - `#4289 <https://github.com/ansys/pyfluent/pull/4289>`_

        * - Update ``contributors.md`` with the latest contributors
          - `#4294 <https://github.com/ansys/pyfluent/pull/4294>`_

        * - Update to use objects.
          - `#4295 <https://github.com/ansys/pyfluent/pull/4295>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - static class attributes
          - `#4174 <https://github.com/ansys/pyfluent/pull/4174>`_

        * - update CHANGELOG for v0.33.0
          - `#4206 <https://github.com/ansys/pyfluent/pull/4206>`_

        * - update CHANGELOG for v0.34.dev0
          - `#4209 <https://github.com/ansys/pyfluent/pull/4209>`_

        * - Add SECURITY.md file [skip tests]
          - `#4227 <https://github.com/ansys/pyfluent/pull/4227>`_

        * - Enable beta features
          - `#4235 <https://github.com/ansys/pyfluent/pull/4235>`_

        * - Add a new warning category for fluent development version usage.
          - `#4255 <https://github.com/ansys/pyfluent/pull/4255>`_

        * - Update 26.1 image tag to v26.1.latest
          - `#4281 <https://github.com/ansys/pyfluent/pull/4281>`_

        * - Use the new image name for version >=26.1
          - `#4291 <https://github.com/ansys/pyfluent/pull/4291>`_

        * - Use units release >= 0.7.0
          - `#4296 <https://github.com/ansys/pyfluent/pull/4296>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Updates to optislang integration tests
          - `#4269 <https://github.com/ansys/pyfluent/pull/4269>`_


`0.34.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.34.dev0>`_ - June 24, 2025
========================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Make graphics driver null except in gui / hidden_gui modes
          - `#4149 <https://github.com/ansys/pyfluent/pull/4149>`_

        * - Add builtin commands
          - `#4164 <https://github.com/ansys/pyfluent/pull/4164>`_

        * - Add helper methods to specify a set of Fluent versions
          - `#4172 <https://github.com/ansys/pyfluent/pull/4172>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Backward compatibility of health_check
          - `#4146 <https://github.com/ansys/pyfluent/pull/4146>`_

        * - removing invalid pyproject.toml entry
          - `#4148 <https://github.com/ansys/pyfluent/pull/4148>`_

        * - container launch issues
          - `#4163 <https://github.com/ansys/pyfluent/pull/4163>`_

        * - Fix an issue with API code cache restore
          - `#4167 <https://github.com/ansys/pyfluent/pull/4167>`_

        * - Fix an issue in returning parameter units
          - `#4177 <https://github.com/ansys/pyfluent/pull/4177>`_

        * - Relax error message comparison in test
          - `#4180 <https://github.com/ansys/pyfluent/pull/4180>`_

        * - Fix an issue when settings child is also an alias.
          - `#4188 <https://github.com/ansys/pyfluent/pull/4188>`_

        * - nightly optislang integration tests
          - `#4189 <https://github.com/ansys/pyfluent/pull/4189>`_

        * - No warning for None values and remove a doc dependency
          - `#4197 <https://github.com/ansys/pyfluent/pull/4197>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Semantic search enhancements
          - `#4098 <https://github.com/ansys/pyfluent/pull/4098>`_

        * - Move Fields class to module level.
          - `#4102 <https://github.com/ansys/pyfluent/pull/4102>`_

        * - Rename meshing_rule_file_names [skip tests]
          - `#4112 <https://github.com/ansys/pyfluent/pull/4112>`_

        * - Run each test in its own directory
          - `#4115 <https://github.com/ansys/pyfluent/pull/4115>`_

        * - Update app utilities dict interface
          - `#4116 <https://github.com/ansys/pyfluent/pull/4116>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#4086 <https://github.com/ansys/pyfluent/pull/4086>`_, `#4168 <https://github.com/ansys/pyfluent/pull/4168>`_

        * - Add newline after block statements in examples code for copy-pasting to Python interpreter [skip tests]
          - `#4090 <https://github.com/ansys/pyfluent/pull/4090>`_

        * - minor changes.
          - `#4109 <https://github.com/ansys/pyfluent/pull/4109>`_

        * - Update solver and meshing in examples [skip tests]
          - `#4110 <https://github.com/ansys/pyfluent/pull/4110>`_

        * - Update event docs. [skip tests]
          - `#4118 <https://github.com/ansys/pyfluent/pull/4118>`_

        * - Address inconsistencies in naming svars.
          - `#4119 <https://github.com/ansys/pyfluent/pull/4119>`_

        * - Correct a typo [skip tests]
          - `#4123 <https://github.com/ansys/pyfluent/pull/4123>`_

        * - Rename solver and meshing in user docs [skip tests]
          - `#4142 <https://github.com/ansys/pyfluent/pull/4142>`_

        * - Add section for jupyterlab code-completion in FAQ [skip-tests]
          - `#4196 <https://github.com/ansys/pyfluent/pull/4196>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.32.dev1
          - `#4080 <https://github.com/ansys/pyfluent/pull/4080>`_

        * - update CHANGELOG for v0.32.0
          - `#4084 <https://github.com/ansys/pyfluent/pull/4084>`_

        * - update CHANGELOG for v0.33.dev0
          - `#4085 <https://github.com/ansys/pyfluent/pull/4085>`_

        * - Remove post_objects from core repo.
          - `#4089 <https://github.com/ansys/pyfluent/pull/4089>`_

        * - skip test_search
          - `#4104 <https://github.com/ansys/pyfluent/pull/4104>`_

        * - Update examples wrt viz
          - `#4106 <https://github.com/ansys/pyfluent/pull/4106>`_

        * - Update the warning throw from '_get_create_instance_args'
          - `#4120 <https://github.com/ansys/pyfluent/pull/4120>`_

        * - Expose field data request objects from core module.
          - `#4138 <https://github.com/ansys/pyfluent/pull/4138>`_

        * - Add warning while using Fluent develop branch.
          - `#4140 <https://github.com/ansys/pyfluent/pull/4140>`_

        * - Fix examples workflow [skip tests]
          - `#4141 <https://github.com/ansys/pyfluent/pull/4141>`_

        * - Set permissions for CI [skip tests]
          - `#4144 <https://github.com/ansys/pyfluent/pull/4144>`_

        * - Resolve unpinned tag security warnings [skip tests]
          - `#4152 <https://github.com/ansys/pyfluent/pull/4152>`_

        * - Fix github caching for codegen
          - `#4158 <https://github.com/ansys/pyfluent/pull/4158>`_

        * - Perform deprecation call from generated data.
          - `#4162 <https://github.com/ansys/pyfluent/pull/4162>`_

        * - update CHANGELOG for v0.32.2
          - `#4173 <https://github.com/ansys/pyfluent/pull/4173>`_

        * - Disable codacy [skip tests]
          - `#4176 <https://github.com/ansys/pyfluent/pull/4176>`_

        * - Delete remove docker image step [skip tests]
          - `#4200 <https://github.com/ansys/pyfluent/pull/4200>`_

        * - Fix nightly dev test run workflow
          - `#4201 <https://github.com/ansys/pyfluent/pull/4201>`_

        * - Fix nightly dev docs [skip tests]
          - `#4203 <https://github.com/ansys/pyfluent/pull/4203>`_


`0.32.2 <https://github.com/ansys/pyfluent/releases/tag/v0.32.2>`_ - June 17, 2025
==================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Fix performance issues while settings boundary condition
          - `#4166 <https://github.com/ansys/pyfluent/pull/4166>`_


`0.32.0 <https://github.com/ansys/pyfluent/releases/tag/v0.32.0>`_ - May 29, 2025
=================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Remote file transfer strategy
          - `#4062 <https://github.com/ansys/pyfluent/pull/4062>`_

        * - Context managers
          - `#4073 <https://github.com/ansys/pyfluent/pull/4073>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - scheme_eval.
          - `#4042 <https://github.com/ansys/pyfluent/pull/4042>`_

        * - health_check
          - `#4048 <https://github.com/ansys/pyfluent/pull/4048>`_

        * - pyfluent_enums -> launch_options
          - `#4054 <https://github.com/ansys/pyfluent/pull/4054>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#4030 <https://github.com/ansys/pyfluent/pull/4030>`_

        * - Update automotive brake thermal analysis [skip tests]
          - `#4049 <https://github.com/ansys/pyfluent/pull/4049>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.31.0
          - `#4044 <https://github.com/ansys/pyfluent/pull/4044>`_

        * - update CHANGELOG for v0.32.dev0
          - `#4047 <https://github.com/ansys/pyfluent/pull/4047>`_

        * - skip tests for nightly tests to pass [skip tests]
          - `#4056 <https://github.com/ansys/pyfluent/pull/4056>`_

        * - clean up units business
          - `#4057 <https://github.com/ansys/pyfluent/pull/4057>`_

        * - Update 2d Meshing test.
          - `#4072 <https://github.com/ansys/pyfluent/pull/4072>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Activate 2d meshing tests for 25 R1
          - `#3281 <https://github.com/ansys/pyfluent/pull/3281>`_


`0.31.0 <https://github.com/ansys/pyfluent/releases/tag/v0.31.0>`_ - May 21, 2025

`0.32.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.32.dev0>`_ - May 22, 2025

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Docker compose support
          - `#3872 <https://github.com/ansys/pyfluent/pull/3872>`_

        * - Update launch function API design
          - `#3919 <https://github.com/ansys/pyfluent/pull/3919>`_

        * - physical quantities baseline code
          - `#3988 <https://github.com/ansys/pyfluent/pull/3988>`_

        * - physical quantities 2
          - `#4015 <https://github.com/ansys/pyfluent/pull/4015>`_

        * - Check if fluent exe exists in AWP_ROOT path while determining the Fluent version to launch
          - `#4024 <https://github.com/ansys/pyfluent/pull/4024>`_

        * - Extend use of VariableCatalog
          - `#4033 <https://github.com/ansys/pyfluent/pull/4033>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - manual stage for add-license-header [skip tests]
          - `#3944 <https://github.com/ansys/pyfluent/pull/3944>`_

        * - Handle exceptions from third-party libraries during docker call
          - `#3994 <https://github.com/ansys/pyfluent/pull/3994>`_

        * - Fix server-side error in builtin settings objects
          - `#3996 <https://github.com/ansys/pyfluent/pull/3996>`_

        * - Improve subprocess.Popen handling
          - `#4003 <https://github.com/ansys/pyfluent/pull/4003>`_

        * - Decorator warning message
          - `#4021 <https://github.com/ansys/pyfluent/pull/4021>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update meshing doc after switching to solver
          - `#3962 <https://github.com/ansys/pyfluent/pull/3962>`_

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#3964 <https://github.com/ansys/pyfluent/pull/3964>`_, `#4013 <https://github.com/ansys/pyfluent/pull/4013>`_

        * - Adding Mixing Tank Example [skip tests]
          - `#3966 <https://github.com/ansys/pyfluent/pull/3966>`_

        * - Add Docker and Podman compose docs [skip tests]
          - `#4001 <https://github.com/ansys/pyfluent/pull/4001>`_

        * - Show deprecated APIs
          - `#4007 <https://github.com/ansys/pyfluent/pull/4007>`_

        * - use variable catalog
          - `#4025 <https://github.com/ansys/pyfluent/pull/4025>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.31.dev1
          - `#3974 <https://github.com/ansys/pyfluent/pull/3974>`_

        * - Fix code style [skip tests]
          - `#3977 <https://github.com/ansys/pyfluent/pull/3977>`_, `#3978 <https://github.com/ansys/pyfluent/pull/3978>`_

        * - update CHANGELOG for v0.30.5
          - `#3981 <https://github.com/ansys/pyfluent/pull/3981>`_

        * - Update error message for attribute errors from Solver.
          - `#3982 <https://github.com/ansys/pyfluent/pull/3982>`_

        * - Search for undocumented fields in codebase
          - `#3984 <https://github.com/ansys/pyfluent/pull/3984>`_

        * - v0.30.5 changelog [skip tests]
          - `#3986 <https://github.com/ansys/pyfluent/pull/3986>`_

        * - Add a file describing the columns of field_level_help.csv
          - `#3995 <https://github.com/ansys/pyfluent/pull/3995>`_

        * - Refactor settings_root
          - `#4016 <https://github.com/ansys/pyfluent/pull/4016>`_

        * - Minor improvements.
          - `#4018 <https://github.com/ansys/pyfluent/pull/4018>`_

        * - Fix datatype in field_level_help.csv [skip tests]
          - `#4029 <https://github.com/ansys/pyfluent/pull/4029>`_

  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update test w.r.t. recent exposure flag changes in data-model.
          - `#4031 <https://github.com/ansys/pyfluent/pull/4031>`_


`0.31.dev1 <https://github.com/ansys/pyfluent/releases/tag/v0.31.dev1>`_ - April 29, 2025
=========================================================================================

`0.30.5 <https://github.com/ansys/pyfluent/releases/tag/v0.30.5>`_ - April 29, 2025
===================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Enhanced error handling in Settings API
          - `#3825 <https://github.com/ansys/pyfluent/pull/3825>`_

        * - Object based field data access (unifying the interface).
          - `#3827 <https://github.com/ansys/pyfluent/pull/3827>`_

        * - Support PRE_POST mode
          - `#3853 <https://github.com/ansys/pyfluent/pull/3853>`_

        * - codegen for datamodel command arguments
          - `#3865 <https://github.com/ansys/pyfluent/pull/3865>`_

        * - Register multiple event types in register_callback()
          - `#3924 <https://github.com/ansys/pyfluent/pull/3924>`_

        * - Support unsuppressing prompts in scheme_eval
          - `#3963 <https://github.com/ansys/pyfluent/pull/3963>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - deprecated flag for flobject.py
          - `#3953 <https://github.com/ansys/pyfluent/pull/3953>`_

        * - Make version attr private to avoid conflict with child setting with same name.
          - `#3830 <https://github.com/ansys/pyfluent/pull/3830>`_

        * - Get dependency version [skip tests]
          - `#3842 <https://github.com/ansys/pyfluent/pull/3842>`_

        * - Updates for linux support & visualization minor changes
          - `#3843 <https://github.com/ansys/pyfluent/pull/3843>`_

        * - field-level-help at runtime for datamodel_se objects
          - `#3859 <https://github.com/ansys/pyfluent/pull/3859>`_

        * - Avoid file name as native Python package
          - `#3861 <https://github.com/ansys/pyfluent/pull/3861>`_

        * - Minor issue in task.add_child_and_update
          - `#3875 <https://github.com/ansys/pyfluent/pull/3875>`_

        * - Fix missing field-level help at various levels
          - `#3879 <https://github.com/ansys/pyfluent/pull/3879>`_

        * - Remove license header hook [skip tests]
          - `#3925 <https://github.com/ansys/pyfluent/pull/3925>`_

        * - Fix for the exit scenario while launching in lightweight mode
          - `#3935 <https://github.com/ansys/pyfluent/pull/3935>`_

        * - Create directory within the current user's home
          - `#3937 <https://github.com/ansys/pyfluent/pull/3937>`_

        * - Update mount_source for container FTS [skip tests]
          - `#3941 <https://github.com/ansys/pyfluent/pull/3941>`_

        * - Nightly meshing tests.
          - `#3943 <https://github.com/ansys/pyfluent/pull/3943>`_

        * - Nightly dev doc CI run.
          - `#3945 <https://github.com/ansys/pyfluent/pull/3945>`_

        * - Fix deprecated behaviour
          - `#3948 <https://github.com/ansys/pyfluent/pull/3948>`_

        * - Raise AttributeError for non-existing meshing objects after switch_to solver.
          - `#3949 <https://github.com/ansys/pyfluent/pull/3949>`_

        * - deprecated flag for flobject.py
          - `#3953 <https://github.com/ansys/pyfluent/pull/3953>`_

        * - Update reduction test and re-implement it.
          - `#3958 <https://github.com/ansys/pyfluent/pull/3958>`_

        * - Enable Scheme mode when py=False is set
          - `#3961 <https://github.com/ansys/pyfluent/pull/3961>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ansys-units version
          - `#3826 <https://github.com/ansys/pyfluent/pull/3826>`_


  .. tab-item:: Miscellaneous

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - field data transaction
          - `#3819 <https://github.com/ansys/pyfluent/pull/3819>`_

        * - internal interface of field data
          - `#3858 <https://github.com/ansys/pyfluent/pull/3858>`_

        * - Update test_remote_grpc_fts_container
          - `#3915 <https://github.com/ansys/pyfluent/pull/3915>`_

        * - Add timeout_loop for health check
          - `#3917 <https://github.com/ansys/pyfluent/pull/3917>`_

        * - Update enhanced meshing wf tests w.r.t. docs.
          - `#3930 <https://github.com/ansys/pyfluent/pull/3930>`_

        * - Update field data output.
          - `#3934 <https://github.com/ansys/pyfluent/pull/3934>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update ``CONTRIBUTORS.md`` with the latest contributors
          - `#3902 <https://github.com/ansys/pyfluent/pull/3902>`_

        * - Direct users to use virtual env if Ansys Python is used.
          - `#3904 <https://github.com/ansys/pyfluent/pull/3904>`_

        * - Update file transfer docs
          - `#3916 <https://github.com/ansys/pyfluent/pull/3916>`_

        * - Added an end-to-end example focused on Turbomachinery [skip tests]
          - `#3947 <https://github.com/ansys/pyfluent/pull/3947>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.31.dev0
          - `#3821 <https://github.com/ansys/pyfluent/pull/3821>`_

        * - Replace FLUENT_PRECISION_MODE global with runtime check
          - `#3829 <https://github.com/ansys/pyfluent/pull/3829>`_

        * - update CHANGELOG for v0.30.1
          - `#3838 <https://github.com/ansys/pyfluent/pull/3838>`_

        * - Do not sync labels [skip tests]
          - `#3840 <https://github.com/ansys/pyfluent/pull/3840>`_

        * - update CHANGELOG for v0.30.2
          - `#3849 <https://github.com/ansys/pyfluent/pull/3849>`_

        * - Reduce timeout for unittests
          - `#3851 <https://github.com/ansys/pyfluent/pull/3851>`_

        * - Update nightly doc build workflow [skip tests]
          - `#3854 <https://github.com/ansys/pyfluent/pull/3854>`_

        * - Workflow to use latest Fluent image in CI [skip tests]
          - `#3867 <https://github.com/ansys/pyfluent/pull/3867>`_

        * - Add script to write field-level help info from server [skip tests]
          - `#3921 <https://github.com/ansys/pyfluent/pull/3921>`_

        * - update CHANGELOG for v0.30.3
          - `#3928 <https://github.com/ansys/pyfluent/pull/3928>`_

        * - update CHANGELOG for v0.30.4
          - `#3955 <https://github.com/ansys/pyfluent/pull/3955>`_

        * - Update 2d meshing test and doc.
          - `#3965 <https://github.com/ansys/pyfluent/pull/3965>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Test that Fluent error message is recovered in PyFluent
          - `#3824 <https://github.com/ansys/pyfluent/pull/3824>`_

        * - Update test.
          - `#3881 <https://github.com/ansys/pyfluent/pull/3881>`_

        * - Enable the tests which are now passing in nightly
          - `#3893 <https://github.com/ansys/pyfluent/pull/3893>`_


`0.30.4 <https://github.com/ansys/pyfluent/releases/tag/v0.30.4>`_ - April 24, 2025
===================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Skip test_reduction_does_not_modify_case [skip tests]
          - `#3939 <https://github.com/ansys/pyfluent/pull/3939>`_

        * - Preprocess xml content before sending it to ElementTree parser
          - `#3951 <https://github.com/ansys/pyfluent/pull/3951>`_


`0.30.3 <https://github.com/ansys/pyfluent/releases/tag/v0.30.3>`_ - April 11, 2025
===================================================================================

.. tab-set::


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update enhanced meshing workflow docs.
          - `#3874 <https://github.com/ansys/pyfluent/pull/3874>`_


`0.30.2 <https://github.com/ansys/pyfluent/releases/tag/v0.30.2>`_ - March 18, 2025
===================================================================================

.. tab-set::


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Use defusedxml
          - `#3841 <https://github.com/ansys/pyfluent/pull/3841>`_


`0.30.1 <https://github.com/ansys/pyfluent/releases/tag/v0.30.1>`_ - March 18, 2025
===================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Remove lxml
          - `#3832 <https://github.com/ansys/pyfluent/pull/3832>`_


`0.30.dev4 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev4>`_ - March 11, 2025
=========================================================================================

.. tab-set::


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.30.dev4
          - `#3815 <https://github.com/ansys/pyfluent/pull/3815>`_


`0.30.dev4 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev4>`_ - March 10, 2025
=========================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Utility to test viability of grpc connection
          - `#3766 <https://github.com/ansys/pyfluent/pull/3766>`_

        * - Use 'deprecated-version' flag for settings-api classes
          - `#3802 <https://github.com/ansys/pyfluent/pull/3802>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Keep switch-to-meshing as hidden to fix Fluent journal replay.
          - `#3792 <https://github.com/ansys/pyfluent/pull/3792>`_

        * - Fix python_name issue in runtime python classes
          - `#3797 <https://github.com/ansys/pyfluent/pull/3797>`_


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - add solver to example usage command
          - `#3788 <https://github.com/ansys/pyfluent/pull/3788>`_

        * - Add doc for journal conversion [skip tests]
          - `#3791 <https://github.com/ansys/pyfluent/pull/3791>`_

        * - Fix built in settings doc [skip tests]
          - `#3807 <https://github.com/ansys/pyfluent/pull/3807>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - update CHANGELOG for v0.30.dev3
          - `#3790 <https://github.com/ansys/pyfluent/pull/3790>`_

        * - Remove compare_flobject.py [skip tests]
          - `#3793 <https://github.com/ansys/pyfluent/pull/3793>`_

        * - Resolve dependency conflict
          - `#3800 <https://github.com/ansys/pyfluent/pull/3800>`_


`0.30.dev3 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev3>`_ - 2025-02-28
=====================================================================================

Fixed
^^^^^

- Better way to copy the current function argument values `#3751 <https://github.com/ansys/pyfluent/pull/3751>`_
- Minor issues in PyConsole. `#3770 <https://github.com/ansys/pyfluent/pull/3770>`_
- Invalid surface_ids check for field_data. `#3773 <https://github.com/ansys/pyfluent/pull/3773>`_
- Resolve MRO for _InputFile `#3774 <https://github.com/ansys/pyfluent/pull/3774>`_
- Support Group type argument during codegen `#3777 <https://github.com/ansys/pyfluent/pull/3777>`_
- update pyi files to match release `#3778 <https://github.com/ansys/pyfluent/pull/3778>`_
- Fix for nested alias `#3780 <https://github.com/ansys/pyfluent/pull/3780>`_
- input/output types for completer icons `#3781 <https://github.com/ansys/pyfluent/pull/3781>`_


Miscellaneous
^^^^^^^^^^^^^

- Remove vulnerabilities check `#3768 <https://github.com/ansys/pyfluent/pull/3768>`_
- Remove 'rename' from Enhanced Meshing Workflow top level. `#3776 <https://github.com/ansys/pyfluent/pull/3776>`_


Documentation
^^^^^^^^^^^^^

- Update local doc build instructions [skip tests] `#3756 <https://github.com/ansys/pyfluent/pull/3756>`_
- search engine optimization `#3761 <https://github.com/ansys/pyfluent/pull/3761>`_
- clean doc strs `#3762 <https://github.com/ansys/pyfluent/pull/3762>`_
- Update cheat sheet link [skip tests] `#3772 <https://github.com/ansys/pyfluent/pull/3772>`_
- Update meshing docs [skip-tests]. `#3779 <https://github.com/ansys/pyfluent/pull/3779>`_


Maintenance
^^^^^^^^^^^

- update CHANGELOG for v0.30.dev2 `#3759 <https://github.com/ansys/pyfluent/pull/3759>`_
- Reduce min grpcio-status version `#3764 <https://github.com/ansys/pyfluent/pull/3764>`_
- Specify PyFluent package version at a single location `#3767 <https://github.com/ansys/pyfluent/pull/3767>`_

`0.30.dev2 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev2>`_ - 2025-02-20
=====================================================================================

Miscellaneous
^^^^^^^^^^^^^

- Update PyLocalContainer to update _collection. `#3757 <https://github.com/ansys/pyfluent/pull/3757>`_


Maintenance
^^^^^^^^^^^

- update CHANGELOG for v0.30.dev1 `#3753 <https://github.com/ansys/pyfluent/pull/3753>`_

`0.30.dev1 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev1>`_ - 2025-02-19
=====================================================================================

Added
^^^^^

- Use new data-model api. `#3728 <https://github.com/ansys/pyfluent/pull/3728>`_


Fixed
^^^^^

- Enable app_utilities test for 25R2 `#3702 <https://github.com/ansys/pyfluent/pull/3702>`_
- Safely delete para env vars `#3745 <https://github.com/ansys/pyfluent/pull/3745>`_


Miscellaneous
^^^^^^^^^^^^^

- Update docstring and check file extension in Mesh class `#3727 <https://github.com/ansys/pyfluent/pull/3727>`_
- Rename warnings.py to fix examples workflow `#3734 <https://github.com/ansys/pyfluent/pull/3734>`_
- Revert the new dm api as default. `#3742 <https://github.com/ansys/pyfluent/pull/3742>`_
- __collection -> _collection for MutableMappings. `#3749 <https://github.com/ansys/pyfluent/pull/3749>`_


Documentation
^^^^^^^^^^^^^

- Update launch_fluent snippets [skip tests] `#3726 <https://github.com/ansys/pyfluent/pull/3726>`_
- Build nightly dev docs with Fluent 25.2 `#3736 <https://github.com/ansys/pyfluent/pull/3736>`_


Maintenance
^^^^^^^^^^^

- update CHANGELOG for v0.30.dev0 `#3724 <https://github.com/ansys/pyfluent/pull/3724>`_
- Add workflow for examples [skip tests] `#3730 <https://github.com/ansys/pyfluent/pull/3730>`_
- Fix examples workflow [skip tests] `#3732 <https://github.com/ansys/pyfluent/pull/3732>`_
- Fix labels [skip tests] `#3741 <https://github.com/ansys/pyfluent/pull/3741>`_

`0.30.dev0 <https://github.com/ansys/pyfluent/releases/tag/v0.30.dev0>`_ - 2025-02-07
=====================================================================================

Added
^^^^^

- remove application of mapped metadata `#3713 <https://github.com/ansys/pyfluent/pull/3713>`_


Fixed
^^^^^

- Update dependencies [skip tests] `#3710 <https://github.com/ansys/pyfluent/pull/3710>`_
- Update token and contributing doc [skip tests] `#3718 <https://github.com/ansys/pyfluent/pull/3718>`_


Miscellaneous
^^^^^^^^^^^^^

- some minor test improvements `#3711 <https://github.com/ansys/pyfluent/pull/3711>`_


Documentation
^^^^^^^^^^^^^

- Update built-in settings doc and fix doc warnings [skip-tests] `#3708 <https://github.com/ansys/pyfluent/pull/3708>`_
- Fix warnings in field data and reduction docs [skip tests] `#3712 <https://github.com/ansys/pyfluent/pull/3712>`_
- Update docs to connect Fluent launched on Linux [skip tests] `#3721 <https://github.com/ansys/pyfluent/pull/3721>`_


Maintenance
^^^^^^^^^^^

- Get hanging test names by parsing the GitHub logs [skip tests] `#3714 <https://github.com/ansys/pyfluent/pull/3714>`_
- update CHANGELOG for v0.29.0 `#3719 <https://github.com/ansys/pyfluent/pull/3719>`_

`0.29.0 <https://github.com/ansys/pyfluent/releases/tag/v0.29.0>`_ - 2025-02-06
===============================================================================

Added
^^^^^

- Implement automatic changelog `#3667 <https://github.com/ansys/pyfluent/pull/3667>`_
- Change working directory `#3691 <https://github.com/ansys/pyfluent/pull/3691>`_


Fixed
^^^^^

- Dimensionality correction in PIM launcher `#3673 <https://github.com/ansys/pyfluent/pull/3673>`_


Dependencies
^^^^^^^^^^^^

- Update local doc build instructions `#3671 <https://github.com/ansys/pyfluent/pull/3671>`_
- bump sphinx from 7.4.7 to 8.1.3 `#3696 <https://github.com/ansys/pyfluent/pull/3696>`_
- bump sphinx-autodoc-typehints from 2.3.0 to 3.0.1 `#3697 <https://github.com/ansys/pyfluent/pull/3697>`_
- bump the dependencies group across 1 directory with 4 updates `#3700 <https://github.com/ansys/pyfluent/pull/3700>`_
- Bump version to v0.29.0 `#3705 <https://github.com/ansys/pyfluent/pull/3705>`_


Miscellaneous
^^^^^^^^^^^^^

- Update type of parameter `#3681 <https://github.com/ansys/pyfluent/pull/3681>`_
- Use consistent file save format in the example scripts `#3682 <https://github.com/ansys/pyfluent/pull/3682>`_
- Raise an exception for Python journaling in 22R2 `#3684 <https://github.com/ansys/pyfluent/pull/3684>`_
- Update mesh file format `#3686 <https://github.com/ansys/pyfluent/pull/3686>`_
- Add verbose option for allapigen.py `#3690 <https://github.com/ansys/pyfluent/pull/3690>`_
- Update launchers `#3694 <https://github.com/ansys/pyfluent/pull/3694>`_


Documentation
^^^^^^^^^^^^^

- Document how to launch a PIM session `#3679 <https://github.com/ansys/pyfluent/pull/3679>`_
- Update file transfer docs for PIM [skip tests] `#3689 <https://github.com/ansys/pyfluent/pull/3689>`_
- Update launcher docs [skip tests] `#3698 <https://github.com/ansys/pyfluent/pull/3698>`_
- Fix examples gallery [skip tests] `#3699 <https://github.com/ansys/pyfluent/pull/3699>`_
- Hyperlink to key APIs [skip tests] `#3701 <https://github.com/ansys/pyfluent/pull/3701>`_
- Remove parameters section for settings commands [skip tests] `#3703 <https://github.com/ansys/pyfluent/pull/3703>`_


Maintenance
^^^^^^^^^^^

- Integrate ansys-tools-report `#3675 <https://github.com/ansys/pyfluent/pull/3675>`_
- Unpin twine version `#3683 <https://github.com/ansys/pyfluent/pull/3683>`_
- Update license file `#3687 <https://github.com/ansys/pyfluent/pull/3687>`_

.. vale on