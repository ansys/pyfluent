.. _ref_launch_guide:

Launching and connecting to Fluent
==================================

This guide explains how to start and connect to Ansys Fluent sessions using PyFluent. It covers common workflows such as
:ref:`Launch from local installation <launch_from_local_installation>`, :ref:`Launch in a container <launch_in_container>`,
or :ref:`Connect to an existing session <connect_to_existing_session>`. Examples are provided for initializing Fluent in
meshing, solution, and post-processing modes.

Advanced launch options, such as :ref:`selecting the user interface <select_ui_mode>`,
:ref:`precision <select_precision>`, :ref:`dimensionality <select_dimension>`, and
:ref:`parallel settings <parallel_settings>`, are also described. The document includes guidance for :ref:`running Fluent under job
schedulers like Slurm <scheduler_support>`, :ref:`using PyFluent in PIM environments <pypim_guide>`, and configuring remote connections
across Windows, Linux, and WSL systems.

.. _launch_from_local_installation:

Launch from local installation
------------------------------

.. vale Google.Spacing = NO

The :meth:`from_install() <ansys.fluent.core.execution.session.session.BaseSession.from_install>` method launches Fluent using a locally installed version of Ansys Fluent.

Use this method when:

- You have Fluent installed on your local machine.
- You want to run Fluent from Python without needing tools like Docker or Podman.

**Example:**

.. code-block:: python

  from ansys.fluent.core import (
      Meshing,
      PrePost,
      PureMeshing,
      Solver,
      SolverAero,
      SolverIcing,
  )

  meshing = Meshing.from_install()
  pure_meshing = PureMeshing.from_install()
  solver = Solver.from_install()
  solver_aero = SolverAero.from_install()
  solver_icing = SolverIcing.from_install()
  pre_post = PrePost.from_install()

Fluent Aero supports only three-dimensional simulations. 
The ``dimension`` argument is deprecated for the ``SolverAero`` launch methods.
If 2D is requested through these methods, a warning is issued and Fluent Aero
starts in 3D.

Reading case and data files at launch
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use ``case_file_name`` to read only a case file, or ``case_data_file_name``
to read both a case and its data. Both arguments take the **case file path**;
providing both arguments raises an error.

For ``case_data_file_name``, the data file must be in the same directory and
have the same name except for ``.dat`` instead of ``.cas``. For example,
``example.cas.h5`` requires ``example.dat.h5`` beside it. The launcher checks
that the case file, and the data file when requested, exist before starting
Fluent. Relative paths are checked against ``cwd`` when supplied, or the
current working directory otherwise.

.. code-block:: python

  from ansys.fluent.core import Solver

  solver = Solver.from_install(case_file_name=r"C:\simulation\example.cas.h5")
  # Alternatively, read both example.cas.h5 and example.dat.h5.
  solver = Solver.from_install(case_data_file_name=r"C:\simulation\example.cas.h5")


.. _launch_in_container:

Launch in a container
---------------------

The :meth:`from_container() <ansys.fluent.core.execution.session.session.BaseSession.from_container>` method launches Fluent inside a Docker container.
Pass ``use_docker_compose=True`` or ``use_podman_compose=True`` to use Docker Compose or Podman Compose, respectively.

Use this method when:

- You are working in a containerized setup.
- You need to configure port mappings.
- You're running isolated or parallel sessions.

**Example:**

.. code-block:: python

  from ansys.fluent.core import (
      FluentVersion,
      Meshing,
      PrePost,
      PureMeshing,
      Solver,
      SolverAero,
      SolverIcing,
  )
  from ansys.fluent.core.utils.networking import get_free_port

  port_1 = get_free_port()
  port_2 = get_free_port()
  container_dict = {"ports": {f"{port_1}": port_1, f"{port_2}": port_2}}

  meshing = Meshing.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_docker_compose=True)
  pure_meshing = PureMeshing.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_podman_compose=True)
  solver = Solver.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_docker_compose=True)
  solver_aero = SolverAero.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_podman_compose=True)
  solver_icing = SolverIcing.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_docker_compose=True)
  pre_post = PrePost.from_container(container_dict=container_dict, product_version=FluentVersion.v252, use_podman_compose=True)


.. _connect_to_existing_session:

Connect to an existing session
------------------------------

The :meth:`from_connection() <ansys.fluent.core.execution.session.session.BaseSession.from_connection>` method connects to an externally launched Fluent session from a local or remote Python process.

**Prerequisites**

Before connecting, start Fluent with ``<fluent_executable> -sifile=<server_info_file_name>``
to enable the Fluent gRPC server and specify the server info file path.

.. note::

  Fluent writes the IP address, port, and password to the server info file. If you do not
  specify the file path with ``-sifile``, Fluent generates the file in the directory where
  ``fluent.exe`` resides.

  The recommended approach is to connect using the server info file path, which encapsulates
  all connection information.

**Example:**

.. code-block:: python

   from ansys.fluent.core import Solver

   # Connect to the session using the server info file
   solver = Solver.from_connection(server_info_file_name=<server-info-file>)


.. note::

    For more information on meshing session types, see :ref:`ref_session_guide`.
    When connecting to an existing Fluent session:

    - Use ``PureMeshing.from_connection()`` if the session was launched for **meshing only**.
    - Use ``Meshing.from_connection()`` if the session supports **meshing and solving**.

    A ``Meshing`` session type is not recommended for a **meshing-only** session.


.. _connect_to_pim_session:

Launch in `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ mode
----------------------------------------------------------------------

The :meth:`from_pim() <ansys.fluent.core.execution.session.session.BaseSession.from_pim>` method launches Fluent in `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ mode.

Use this method when:

- PyFluent is used within a `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ configured environment.

**Example:**

.. code-block:: python

  from ansys.fluent.core import (
      Meshing,
      PrePost,
      PureMeshing,
      Solver,
      SolverAero,
      SolverIcing,
  )

  meshing = Meshing.from_pim()
  pure_meshing = PureMeshing.from_pim()
  solver = Solver.from_pim()
  solver_aero = SolverAero.from_pim()
  solver_icing = SolverIcing.from_pim()
  pre_post = PrePost.from_pim()


.. vale Google.Spacing = YES

Using :func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`
-------------------------------------------------------------------------------------------

You can use the :func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`
function to start Fluent from Python. This code starts Fluent in the background and starts
Fluent's gRPC server so that commands can be sent to it from the Python interpreter:

.. code:: python

  >>> from ansys.fluent.core import launch_fluent
  >>> solver_session = launch_fluent()


You can use the :func:`connect_to_fluent() <ansys.fluent.core.execution.launcher.launcher.connect_to_fluent>`
function to connect to a running Fluent session that has already started the gRPC server. There are
some options for starting Fluent's gRPC server:

1. Start Fluent with ``<fluent_executable> -sifile=<server_info_file_name>``, or
2. Execute the ``server/start-server`` solution mode TUI command in Fluent, or
3. Execute ``File -> Applications -> Server -> Start...`` from the Fluent GUI ribbon menu in solution mode.

On starting the gRPC server, Fluent writes out a server-info file at ``<server_info_file_name>`` and
prints this information in the console. If you do not specify a particular ``<server_info_file_name>``,
it is automatically generated.

This code connects to a running Fluent session where the server-info file is server.txt in the working
directory:

.. code:: python

  >>> from ansys.fluent.core import connect_to_fluent
  >>> solver_session = connect_to_fluent(
  >>>     server_info_file_name="server.txt"
  >>> )


Launcher options
----------------
The following examples show different ways that you can launch Fluent locally.
For more information, see :func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`.

.. _select_product_version:

Fluent version
~~~~~~~~~~~~~~

.. vale Google.Spacing = NO

This example uses :class:`~ansys.fluent.core.utils.fluent_version.FluentVersion`
to select a Fluent release. If omitted for a local launch, the newest installed
version is used:

.. vale Google.Spacing = YES

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     product_version=FluentVersion.v252
  >>> )


Solution mode
~~~~~~~~~~~~~

.. vale Google.Spacing = NO

These two examples show equivalent ways to launch Fluent in solution mode.
See :class:`~ansys.fluent.core.execution.launcher.launch_options.FluentMode`
for the available session modes:

.. vale Google.Spacing = YES

.. code:: python

  >>> from ansys.fluent.core import FluentMode
  >>> solver_session = launch_fluent(mode=FluentMode.SOLVER)


.. code:: python

  >>> solver_session = launch_fluent()


Meshing mode
~~~~~~~~~~~~
This example shows how to launch Fluent in meshing mode:

.. code:: python

  >>> meshing_session = launch_fluent(
  >>>      mode=FluentMode.MESHING
  >>> )


Pre/post mode
~~~~~~~~~~~~~
Run Ansys Fluent with only setup and post-processing capabilities available. When Fluent is running in pre-post mode it does not allow you to perform calculations.

This example shows how to launch Fluent in Pre/Post mode:

.. code:: python

  >>> pre_post_session = launch_fluent(mode=FluentMode.PRE_POST)


.. _select_precision:

Precision
~~~~~~~~~

.. vale Google.Spacing = NO

This example shows how to launch Fluent in solution mode
and set the floating point precision using
:class:`~ansys.fluent.core.execution.launcher.launch_options.Precision`:

.. vale Google.Spacing = YES

.. code:: python

  >>> from ansys.fluent.core import Precision
  >>> solver_session = launch_fluent(
  >>>      precision=Precision.DOUBLE
  >>> )


.. _select_dimension:

Dimension
~~~~~~~~~

.. vale Google.Spacing = NO

This example shows how to launch Fluent in solution mode and set the
modeling dimension to two using
:class:`~ansys.fluent.core.execution.launcher.launch_options.Dimension`:

.. vale Google.Spacing = YES

.. code:: python

  >>> from ansys.fluent.core import Dimension
  >>> solver_session = launch_fluent(
  >>>      precision=Precision.DOUBLE,
  >>>      dimension=Dimension.TWO
  >>> )


.. _select_ui_mode:

User interface mode
~~~~~~~~~~~~~~~~~~~

.. vale Google.Spacing = NO

Use :class:`~ansys.fluent.core.execution.launcher.launch_options.UIMode`
with the ``ui_mode`` argument to control the Fluent user interface. This example
launches Fluent without the GUI or graphics for an automated workflow:

.. vale Google.Spacing = YES

.. code:: python

  >>> from ansys.fluent.core import UIMode
  >>> solver_session = launch_fluent(
  >>>     ui_mode=UIMode.NO_GUI_OR_GRAPHICS,
  >>> )

To display the Fluent GUI while controlling the session from Python:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     ui_mode=UIMode.GUI,
  >>> )

For local launches, the default is ``UIMode.HIDDEN_GUI`` on Windows and
``UIMode.NO_GUI`` on Linux, unless overridden by configuration.


.. _parallel_settings:

Local parallel
~~~~~~~~~~~~~~
This example shows how to launch Fluent in solution mode and set the
number of processors for local parallel execution:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>      precision=Precision.DOUBLE,
  >>>      dimension=Dimension.TWO,
  >>>      processor_count=2
  >>> )


Distributed parallel
~~~~~~~~~~~~~~~~~~~~
This example shows how to launch Fluent in solution mode with 16 processors
distributed across more than one machine:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     precision=Precision.DOUBLE,
  >>>     dimension=Dimension.THREE,
  >>>     processor_count=16
  >>>     additional_arguments="-cnf=m1:8,m2:8",
  >>> )


.. _working_directory:

Working directory
~~~~~~~~~~~~~~~~~~
You can set the working directory of the Fluent process with the ``cwd`` argument:

.. code:: python

  >>> solver_session = launch_fluent(cwd="/path/to/working/directory")

.. note::
   On Windows, Fluent cannot use a UNC path (for example ``\\server\share``) as its
   working directory. Pass a local directory as ``cwd``, and give absolute UNC paths
   for any case, data, journal, or output files that live on the share. Relative
   paths, and files Fluent writes by default, resolve against the local ``cwd``.

   If you do not pass ``cwd``, Fluent inherits the working directory of your Python
   process. If your script runs from a UNC path, pass an explicit local ``cwd``.


Logging support
---------------
PyFluent has an option to run with logging enabled.
This command enables logging:

.. code:: python

  >>> from ansys.fluent.core.diagnostics.logger import enable
  >>> enable()


For more details, see :ref:`ref_logging_guide`.


.. _scheduler_support:

Scheduler support
-----------------
When PyFluent is used within a job scheduler environment, the :func:`launch_fluent()
<ansys.fluent.core.execution.launcher.launcher.launch_fluent>` function automatically determines
the list of machines and core counts with which to start Fluent. The supported
scheduler environments are Altair Grid Engine (formerly UGE), Sun Grid Engine (SGE),
Load Sharing Facility (LSF), Portable Batch System (PBS), and Slurm.

This example shows a bash shell script that can be submitted to a Slurm
scheduler using the ``sbatch`` command:

.. code:: bash

   #!/bin/bash
   #SBATCH --job-name="pyfluent"
   #SBATCH --nodes=8
   #SBATCH --ntasks=32
   #SBATCH --output="%x_%j.log"
   #SBATCH --partition=mpi01
   #
   # Change to the directory where the Slurm job was submitted
   #
   cd $SLURM_SUBMIT_DIR
   #
   # Activate your favorite Python environment
   #
   export AWP_ROOT252=/apps/ansys_inc/v252
   . ./venv/bin/activate
   #
   # Run a PyFluent script
   #
   python run.py


Here are a few notes about this example:

- Eight machines with a total of 32 cores are requested. Fluent is started with
  the appropriate command line arguments passed to ``-t`` and ``-cnf``.
- The variable ``AWP_ROOT251`` is configured so that PyFluent can find
  the Fluent installation.
- The code assumes that a Python virtual environment was pre-configured with
  PyFluent installed before the job script is submitted to Slurm. You could
  also configure the virtual environment as part of the job script if desired.
- The ``run.py`` file can contain any number of PyFluent commands using any of
  the supported interfaces.

Within the scheduler environment, the
:func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`
function can be used in a few different ways. This example shows how to start
the three-dimensional, double precision version of Fluent on all the requested
machines and cores:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>      precision=Precision.DOUBLE,
  >>>      dimension=Dimension.THREE
  >>> )


You can use the ``processor_count`` argument to set the number of cores that
Fluent uses:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     precision=Precision.DOUBLE,
  >>>     dimension=Dimension.THREE,
  >>>     processor_count=16,
  >>> )


Passing the ``processor_count`` parameter like this forces execution of Fluent on 16
cores, despite the fact that the Slurm submission requests 32 total cores from
the job scheduler. This behavior may be useful in situations where the scheduler
environment allocates all the cores on a machine and you know that Fluent may
not scale well on all the allocated cores.

Finally, if you want to ignore the scheduler allocation, you can pass either the ``-t``
argument or both the ``-t`` and ``-cnf`` arguments to the
:func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>` function
using the ``additional_arguments`` parameter. For local parallel execution, simply pass the
``-t`` argument:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     precision=Precision.DOUBLE,
  >>>     dimension=Dimension.THREE,
  >>>     additional_arguments="-t16"
  >>> )


For distributed parallel processing, you usually pass both parameters:

.. code:: python

  >>> solver_session = launch_fluent(
  >>>     precision=Precision.DOUBLE,
  >>>     dimension=Dimension.THREE,
  >>>     additional_arguments="-t16 -cnf=m1:8,m2:8",
  >>> )


The :func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>` function
also supports the ``scheduler_options`` parameter to submit the Fluent job to a Slurm
scheduler without using any bash script:

.. code:: python

  >>> slurm = launch_fluent(
  >>>     scheduler_options={
  >>>         "scheduler": "slurm",
  >>>         "scheduler_headnode": "<headnode>",
  >>>         "scheduler_queue": "<queue>",
  >>>         "scheduler_account": "<account>"
  >>>     },
  >>>     additional_arguments="-t16 -cnf=m1:8,m2:8",
  >>> )
  >>> solver_session = slurm.result()


.. vale off

The keys ``scheduler_headnode``, ``scheduler_queue`` and ``scheduler_account`` are
optional and should be specified in a similar manner to Fluent's scheduler options.
Here, the :func:`launch_fluent <ansys.fluent.core.execution.launcher.launcher.launch_fluent>`
function returns a :class:`SlurmFuture <ansys.fluent.core.execution.launcher.slurm_launcher.SlurmFuture>`
instance from which the PyFluent session can be extracted. For a detailed usage, see the
documentation of the :mod:`slurm_launcher <ansys.fluent.core.execution.launcher.slurm_launcher>`
module.

.. vale on

The ``scheduler_options`` parameter doesn't support the automatic scheduler allocation,
the ``-t`` and ``-cnf`` arguments must be passed to the
:func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>` function
using the ``additional_arguments`` parameter for distributed parallel processing.

.. _pypim_guide:

Launching a `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ session
---------------------------------------------------------------------------
When PyFluent is used within a `PIM <https://pypim.docs.pyansys.com/version/stable/>`_ configured environment,
:func:`launch_fluent() <ansys.fluent.core.execution.launcher.launcher.launch_fluent>` automatically launches Fluent in
`PIM <https://pypim.docs.pyansys.com/version/stable/>`_ mode. In that same environment it can be launched explicitly
using :func:`create_launcher() <ansys.fluent.core.execution.launcher.launcher.create_launcher>` as follows:

.. code:: python

  >>> from ansys.fluent.core.execution.launcher.launcher import create_launcher
  >>> from ansys.fluent.core.execution.launcher.launch_options import LaunchMode, FluentMode

  >>> pim_meshing_launcher = create_launcher(LaunchMode.PIM, mode=FluentMode.MESHING)
  >>> pim_meshing_session = pim_meshing_launcher()

  >>> pim_solver_launcher = create_launcher(LaunchMode.PIM)
  >>> pim_solver_session = pim_solver_launcher()


.. vale Google.Spacing = NO

See :class:`~ansys.fluent.core.execution.launcher.launch_options.LaunchMode`
for the available launch backends.

.. vale Google.Spacing = YES


Launching Fluent in container mode with Docker Compose or Podman Compose
------------------------------------------------------------------------

Use PyFluent with Docker Compose or Podman Compose to run Fluent in a consistent, reproducible containerized environment.
Pass ``use_docker_compose=True`` or ``use_podman_compose=True`` to use Docker Compose or Podman Compose, respectively.

1. **Docker Compose**

    Prerequisites:

    - `Docker <https://www.docker.com/>`_
    - `Docker Compose <https://docs.docker.com/compose/>`_


2. **Podman Compose**

    Prerequisites:

    - `Podman <https://podman.io/>`_
    - `Podman Compose <https://docs.podman.io/en/latest/markdown/podman-compose.1.html>`_


Example:

Launch Fluent in container mode via PyFluent:

.. code:: python

  >>> from ansys.fluent.core import examples, launch_fluent
  >>> solver_session = launch_fluent(start_container=True, use_docker_compose=True)
  >>> case_file_name = examples.download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
  >>> read_file = solver_session.settings.file.read
  >>> read_file(file_name=case_file_name, file_type=read_file.file_type.CASE)
  >>> solver_session.exit()


Connect to a Fluent container running inside WSL from a Windows host
--------------------------------------------------------------------

1. Launch Fluent container inside WSL

.. code:: console

    docker run -it -p 63084:63084 -v /mnt/d/testing:/testing -e "ANSYSLMD_LICENSE_FILE=<license file or server>" -e "REMOTING_PORTS=63084/portspan=2" <image registry>:v25.2.0 3ddp -gu -sifile=/testing/server.txt
    /ansys_inc/v252/fluent/fluent25.2.0/bin/fluent -r25.2.0 3ddp -gu -sifile=/testing/server.txt

2. Connect from PyFluent running on a Windows host

.. code:: python

  >>> from ansys.fluent.core import connect_to_fluent
  >>> solver_session = connect_to_fluent(ip="localhost", port=63084, password="<password written in server.txt>")


Connecting to a Fluent container running inside Linux from a Windows host
-------------------------------------------------------------------------

1. Launch Fluent container inside Linux

.. code:: console

    ansys_inc/v251/fluent/bin/fluent 3ddp -gu -sifile=server.txt
    cat server.txt
    10.18.19.151:44383
    hbsosnni

2. Connect from PyFluent running on a Windows host

.. code:: python

  >>> from ansys.fluent.core import connect_to_fluent
  >>> solver_session = connect_to_fluent(ip="10.18.19.151", port=44383, password="hbsosnni")


Connecting to Fluent on Windows from a Linux or WSL host
--------------------------------------------------------

This section outlines how to connect to Fluent running on Windows from a Linux or WSL host.
It also includes steps to enable remote file transfer.

  Prerequisites:

    - `Docker <https://www.docker.com/>`_
    - `Build file transfer server <https://filetransfer-server.tools.docs.pyansys.com/version/stable/intro.html#>`_

A. **Set Up Fluent and File Transfer Server on Windows**

1. **Launch Fluent**

   Open a command prompt and run:

   .. code:: console

      ANSYS Inc\v252\fluent\ntbin\win64\fluent.exe 3ddp -sifile=server_info.txt
      type server_info.txt

   Example output:
   ``10.18.44.179:51344``, ``5scj6c8l``

2. **Retrieve Connection Details**

   Get the IP address, port, and password from the `server_info.txt` file.
   Example:
   - IP: ``10.18.44.179``
   - Port: ``51344``
   - Password: ``5scj6c8l``

3. **Start the File Transfer Server**

   From Fluent's working directory, start the container for file-transfer server.

   .. code:: console

      docker run -p 50000:50000 -v %cd%:/home/container/workdir filetransfer-tool-server

4. **Allow Inbound TCP Connections**

   Configure the Windows Firewall:

   - Open: **Control Panel > Windows Defender Firewall > Advanced Settings > Inbound Rules**
   - Right-click **Inbound Rules**, select **New Rule**
   - Choose **Port**, click **Next**
   - Keep **TCP** selected
   - Enter the ports in **Specific local ports**: `51344, 50000` then click **Next**
   - Select **Allow the connection**, click **Next**
   - Leave all profiles (Domain, Private, Public) checked, click **Next**
   - Name the rule: `Inbound TCP for Fluent`

Note: Delete the added inbound rule after the Fluent session is closed.

B. **Connect from Linux or WSL Host**

Run the following Python code to connect to Fluent and transfer files:

.. code:: python

   from ansys.fluent.core import connect_to_fluent
   from ansys.fluent.core.connectivity.file_transfer_service import RemoteFileTransferStrategy

   file_service = RemoteFileTransferStrategy("10.18.44.179", 50000)
   solver_session = connect_to_fluent(ip="10.18.44.179", port=51344, password="5scj6c8l", file_transfer_service=file_service)

   # `mixing_elbow.cas.h5` will be uploaded to remote Fluent working directory
   solver_session.settings.file.read_case(file_name="/home/user_name/mixing_elbow.cas.h5")

   # `elbow_remote.cas.h5` will be downloaded to local working directory
   solver_session.settings.file.write_case(file_name="elbow_remote.cas.h5")


Connecting to Fluent on Linux or WSL from a Windows host
--------------------------------------------------------

This section outlines how to connect to an Fluent running on Linux or WSL from a Windows host.
It also includes steps to enable remote file transfer.

  Prerequisites:

    - `Docker <https://www.docker.com/>`_
    - `Build file transfer server <https://filetransfer-server.tools.docs.pyansys.com/version/stable/intro.html#>`_

A. **Set Up Fluent and File Transfer Server on Linux or WSL**

1. **Launch Fluent**

   Open a shell and run:

   .. code:: console

      ansys_inc/v252/fluent/bin/fluent 3ddp -sifile=server_info.txt
      cat server_info.txt

   Example output:
   ``10.18.19.150:41429``, ``u5s3iivh``

2. **Retrieve Connection Details**

   Get the IP address, port, and password from the `server_info.txt` file.
   Example:
   - IP: ``10.18.19.150``
   - Port: ``41429``
   - Password: ``u5s3iivh``

3. **Start the File Transfer Server**

   From Fluent's working directory, start the container for file-transfer server.

   .. code:: console

      docker run -p 50000:50000 -v `pwd`:/home/container/workdir -u `id -u`:`id -g` filetransfer-tool-server

B. **Connect from Windows Host**

Run the following Python code to connect to Fluent and transfer files:

.. code:: python

   from ansys.fluent.core import connect_to_fluent
   from ansys.fluent.core.connectivity.file_transfer_service import RemoteFileTransferStrategy

   file_service = RemoteFileTransferStrategy("10.18.19.150", 50000)
   solver_session = connect_to_fluent(ip="10.18.19.150", port=41429, password="u5s3iivh", file_transfer_service=file_service)

   # `mixing_elbow.cas.h5` will be uploaded to remote Fluent working directory
   solver_session.settings.file.read_case(file_name="D:\path_to_file\mixing_elbow.cas.h5")

   # `elbow_remote.cas.h5` will be downloaded to local working directory
   solver_session.settings.file.write_case(file_name="elbow_remote.cas.h5")
