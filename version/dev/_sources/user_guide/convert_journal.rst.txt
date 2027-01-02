.. _ref_convert_journal:

Converting TUI journals to Python
=================================

The ``topy`` and ``journal_file_names`` arguments in the :func:`launch_fluent() <ansys.fluent.core.launch_fluent>` function is utilized to convert TUI journals into Python journals. 
This process supports the conversion of multiple TUI journals by passing a list of TUI journal files.

For a shorter call that starts and closes Fluent automatically, use
:func:`convert_journal() <ansys.fluent.core.convert_journal>`:

.. code-block:: python

  >>> from ansys.fluent.core import convert_journal
  >>> convert_journal("journal.jou")
  >>> convert_journal("journal.jou", save_to="journal.py")
  >>> # Convert both journals, in order, into one Python journal.
  >>> convert_journal(["journal_1.jou", "journal_2.jou"], save_to="combined.py")

.. code-block:: python

  >>> from ansys.fluent.core import Solver
  >>> # Write the converted Python commands from journal.jou to journal.py
  >>> solver_session = Solver.from_install(journal_file_names="journal.jou", topy=True)
  >>> solver_session.exit()
  >>>
  >>> # Write the converted Python commands from journal.jou to journal_1.py
  >>> solver_session = Solver.from_install(journal_file_names="journal.jou", topy="journal_1.py")
  >>> solver_session.exit()
  >>>
  >>> # Write the converted Python commands from journal_1.jou and then from journal_2.jou to a single file journal_1_journal_2.py
  >>> solver_session = Solver.from_install(journal_file_names=["journal_1.jou", "journal_2.jou"], topy=True)
  >>> solver_session.exit()
  >>>
  >>> # Write the converted Python commands from journal_1.jou and then from journal_2.jou to journal_1_2.py
  >>> solver_session = Solver.from_install(journal_file_names=["journal_1.jou", "journal_2.jou"], topy="journal_1_2.py")
  >>> solver_session.exit()


Recording a Python journal
==========================

Journaling enables seamless recording and playback of Fluent interactions as Python scripts across PyFluent, Fluent, and 
the Fluent Web UI without requiring adjustments. For additional details, refer to the `Journaling <https://fluent.docs.pyansys.com/version/stable/user_guide/journal.html#journaling>`_ section. 
Here’s how to record a Fluent Python journal:

.. code-block:: python

  >>> solver_session.journal.start(file_name="pyfluent_journal.py")
  <Python code>
  >>> solver_session.journal.stop()


The specified file is created or overwritten, capturing both scripted and interactive actions as Python code until the ``stop()`` method is invoked.

An existing legacy journal can also be run in the current session, optionally
recording the executed commands to a Python journal:

.. code-block:: python

  >>> solver_session.journal.run("journal.jou")
  >>> solver_session.journal.run("journal.jou", save_to="journal.py")

**Limitations**:

   * TUI calls with settings object equivalents are recorded as method calls on those objects.

   * TUI calls without settings object equivalents are recorded as calls to Python TUI command objects. For more information, see the `Using TUI commands <https://fluent.docs.pyansys.com/version/stable/user_guide/legacy/tui.html#using-tui-commands>`_ section.
