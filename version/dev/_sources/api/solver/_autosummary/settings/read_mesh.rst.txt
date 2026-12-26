:orphan:
:html_theme.sidebar_secondary.remove:

.. meta::
   :keywords: solver_session.settings.file.read_mesh, file.read_mesh

.. _read_mesh:

read_mesh
=========

.. _read_mesh_access:

.. rubric:: Access

* :ref:`solver_session.settings <ref_root>`.\ :ref:`file <file>`.\ :ref:`read_mesh <read_mesh>`

.. autoclass:: ansys.fluent.core.generated.v272.solver.settings.read_mesh

.. rubric:: Arguments

================================   =========================

Argument                                             Summary

================================   =========================
:ref:`file_name <file_name_1_9>`   Path of the file to read.

================================   =========================

.. rubric:: Example

.. note::

   Certain arguments cannot be combined. Refer to this section to see each argument's expected value and data type.

.. code-block:: python

   solver_session.settings.file.read_mesh(file_name="mesh.msh.h5")

