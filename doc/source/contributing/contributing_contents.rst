.. _ref_contributing:

========================
Contributing to PyFluent
========================

.. toctree::
   :maxdepth: 1
   :hidden:

   environment_variables

General guidance on contributing to a PyAnsys library appears in the
`Contributing <https://dev.docs.pyansys.com/how-to/contributing.html>`_ topic
in the *PyAnsys Developer's Guide*. Ensure that you are thoroughly familiar with
this guide, paying particular attention to the `Coding Style
<https://dev.docs.pyansys.com/coding-style/index.html#coding-style>`_ topic, before
attempting to contribute to PyFluent.
 
The following contribution information is specific to PyFluent.

Clone the repository
--------------------
Follow the steps in the Development Installation section of :ref:`ref_installation` 
to set PyFluent up in development mode.

Run unit tests
--------------

To run the PyFluent unit tests, execute the following command in the root
(``pyfluent``) directory of the repository:

.. code:: console

    pip install ansys-fluent-core[tests]
    python -m pytest -n 4 --fluent-version=25.1

You can change the Fluent version by replacing ``25.1`` with the version you want to test.

Build documentation
-------------------
The basic HTML build does not require a Fluent installation, API codegen, or
the optional cheat-sheet PDF dependencies. Run these steps from the
repository root:

Optional build settings
~~~~~~~~~~~~~~~~~~~~~~~
Choose any optional content before running the build in step 3:

* ``BUILD_ALL_DOCS=1`` generates the API, settings, object-model, and TUI
  reference pages. If unset, the generation scripts are skipped and the rest
  of the documentation is built without those generated pages. To build the
  reference pages:

  1. Generate the API files by running ``python codegen/allapigen.py`` from
     the repository root. This requires an installed, licensed Ansys Fluent.
  2. Set ``BUILD_ALL_DOCS=1`` before step 3.

* ``PYFLUENT_DOC_SKIP_EXAMPLES=1`` omits the examples gallery. Set it before
  step 3 if you want to omit the gallery.

* ``PYFLUENT_DOC_SKIP_CHEATSHEET=1`` skips the optional cheat sheet. For the
  basic build, set this before step 3:

  * **Windows PowerShell:** ``$env:PYFLUENT_DOC_SKIP_CHEATSHEET = "1"``
  * **Windows Command Prompt:** ``set PYFLUENT_DOC_SKIP_CHEATSHEET=1``
  * **Linux or macOS:** ``export PYFLUENT_DOC_SKIP_CHEATSHEET=1``

  To generate the cheat sheet instead, leave this variable unset and:

  1. Install Poppler:

     * **Windows:** download and unzip
       `Release-24.08.0-0.zip <https://github.com/oschwartz10612/poppler-windows/releases/download/v24.08.0-0/Release-24.08.0-0.zip>`_,
       then add ``<path to>/Release-24.08.0-0/poppler-24.08.0/Library/bin``
       to ``PATH``.
     * **Linux:** run ``sudo apt-get update`` and
       ``sudo apt-get install -y poppler-utils``.
     * **macOS:** install Poppler with ``brew install poppler``.

  2. Install TinyTeX with ``quarto install tinytex --no-prompt --update-path``.
  3. Run the HTML build in step 3 without setting
     ``PYFLUENT_DOC_SKIP_CHEATSHEET``.

Build steps
~~~~~~~~~~~
1. Install the documentation dependencies:

   .. code:: console

       python -m pip install "ansys-fluent-core[docs]"

2. Change to the documentation directory:

   .. code:: console

       cd doc

3. Build the HTML documentation, applying any optional-content settings above:

   * **Windows PowerShell:**

     .. code:: powershell

         .\make.bat html

   * **Windows Command Prompt:**

     .. code:: bat

         make.bat html

   * **Linux or macOS:**

     .. code:: console

         make html

4. Open ``doc/_build/html/index.html`` in a browser.

Adhere to code style
--------------------
PyFluent is compliant with the `PyAnsys code style
<https://dev.docs.pyansys.com/coding-style/index.html>`_. It uses the tool
`pre-commit <https://pre-commit.com/>`_ to check the code style. You can
install and activate this tool with:

.. code:: bash

   python -m pip install pre-commit
   pre-commit install

You can then use the ``style`` rule defined in ``Makefile`` with:

.. code:: bash

   make style

Or, you can directly execute `pre-commit <https://pre-commit.com/>`_ with:

.. code:: bash

    pre-commit run --all-files --show-diff-on-failure

In order to have a nice :ref:`ref_release_notes` section, it is important to follow
the branch and commit names conventions as described in the *PyAnsys Developer's Guide*
`branch <https://dev.docs.pyansys.com/how-to/contributing.html#branch-naming-conventions>`_ and 
`commit <https://dev.docs.pyansys.com/how-to/contributing.html#commit-naming-conventions>`_ naming
sections.

Post issues
-----------
Use the `PyFluent Issues <https://github.com/ansys/pyfluent/issues>`_ page to
submit bug reports and feature requests directly pertaining to PyFluent.

Triage guidance
~~~~~~~~~~~~~~~
Follow this checklist to decide whether the issue belongs to PyFluent or Fluent:

- If the issue relates to a particular Fluent physics model, solver behavior,
  meshing or solver results, or can be reproduced inside Fluent without Python → raise
  it with (`Ansys customer support <https://support.ansys.com>`_ or `Ansys developer forum <https://discuss.ansys.com>`_).
- If the behavior concerns Python packaging, installation, import errors,
  or issues specific to PyFluent → open a PyFluent GitHub issue.
