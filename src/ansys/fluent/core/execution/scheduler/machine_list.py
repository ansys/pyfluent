# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""A module used to provide abstract machine objects for queue system interfaces.

This module provides two objects that help with interfacing Python
scripts with job scheduler environments:

Machine
-------
This is used to represent a single machine allocated by the queue system
and query details about it.

MachineList
-----------
This is used to load and query a queue system machine file. Instances
of this object hold a collection of ``Machine`` objects that are initialized
when the machine file is loaded.
"""

from collections.abc import Iterable, Iterator
import copy


class Machine:
    """Provides an interface for a single machine allocated by a queue system."""

    def __init__(
        self,
        hostName: str,
        numberOfCores: int,
        queueName: str | None = None,
        coreList: str | list[int] | None = None,
    ) -> None:
        """Constructs a machine from the information provided.

        Parameters
        ----------
        hostName : str
            Host name of the machine
        numberOfCores : int
            The number of cores allocated on the machine
        queueName : str
            Optionally specifies the queue the machine is executing in.
        coreList : str | list[int], optional
            Optionally provides the allocated core IDs. Queue host files pass the raw
            text field, such as ``"0,1"`` or ``"UNDEFINED"``.
        """
        self._hostName = hostName
        self._numberOfCores = numberOfCores
        self._queueName = queueName
        self._coreList = coreList

    def __repr__(self) -> str:
        """Returns a string representation for the machine."""
        return f"Hostname:{self._hostName}, Cores: {self._numberOfCores}, Queue: {self._queueName}"

    @property
    def host_name(self) -> str:
        """Returns the hostname listed in the machine file."""
        return self._hostName

    @property
    def number_of_cores(self) -> int:
        """Returns the number of cores allocated on the machine."""
        return self._numberOfCores

    @number_of_cores.setter
    def number_of_cores(self, value: int) -> None:
        self._numberOfCores = value

    @property
    def queue_name(self) -> str | None:
        """Returns the name of the queue the machine is allocated in."""
        return self._queueName

    @property
    def core_list(self) -> str | list[int] | None:
        """Returns a list of core IDs allocated on the machine."""
        return self._coreList


class MachineList:
    """Provides an interface to list of machines allocated by a queue system."""

    def __init__(self, machinesIn: Iterable[Machine] | None = None) -> None:
        """Constructs and initializes an empty machine file object."""
        if machinesIn is None:
            machinesIn = []
        self._machines: list[Machine] = []
        for machine in machinesIn:
            self._machines.append(machine)

    def __len__(self) -> int:
        return self.num_machines

    def __iter__(self) -> Iterator[Machine]:
        return self._machines.__iter__()

    def __getitem__(self, index: int) -> Machine:
        return self._machines[index]

    def __deepcopy__(self, memo: dict[int, object]) -> "MachineList":
        machineList = []
        for m in self.machines:
            machineList.append(m)
        return MachineList(copy.deepcopy(machineList, memo))

    def reset(self) -> None:
        """Resets the machine file data to the initial values."""
        self._machines = []

    def add(self, m: Machine) -> None:
        """Add to machine list."""
        self._machines.append(m)

    def remove(self, m: Machine) -> None:
        """Remove from machine list."""
        self._machines.remove(m)

    def sort_by_core_count(self) -> None:
        """Sorts the machines by core count, reordering the existing data."""
        self._machines.sort(key=lambda machine: machine.number_of_cores, reverse=True)

    def sort_by_core_count_ascending(self) -> None:
        """Sorts the machines by core count, reordering the existing data."""
        self._machines.sort(key=lambda machine: machine.number_of_cores)

    def remove_empty_machines(self) -> None:
        """Removes all machines with 0 cores."""
        self._machines = [m for m in self._machines if m.number_of_cores > 0]

    def move_local_host_to_front(self) -> None:
        """Moves the local host machine to the front of the machine list, creating it if
        it does not exist."""
        import socket

        localHostName = socket.gethostname()
        localHostNameComponents = localHostName.split(".")
        localHostIndex = -1
        for im, m in enumerate(self._machines):
            # Check if hostName == localHostName, comparing as much of the name as possible
            hostNameComponents = m.host_name.split(".")
            imin = min(len(localHostNameComponents), len(hostNameComponents))
            if hostNameComponents[:imin] == localHostNameComponents[:imin]:
                localHostIndex = im
        # If the local host is in the list move it to the beginning
        if localHostIndex > -1:
            localMachine = self._machines.pop(localHostIndex)
            # Place the object in the front of the list
            self._machines.insert(0, localMachine)

    @property
    def machines(self) -> list[Machine]:
        """Returns the entire list of machines."""
        return self._machines

    @property
    def num_machines(self) -> int:
        """Returns the total number of machines."""
        return len(self._machines)

    @property
    def number_of_cores(self) -> int:
        """Returns the total number of cores."""
        return sum([m.number_of_cores for m in self._machines])

    @property
    def max_cores(self) -> int:
        """Returns the maximum number of cores."""
        return max([m.number_of_cores for m in self._machines])

    @property
    def min_cores(self) -> int:
        """Returns the minimum number of cores."""
        return min([m.number_of_cores for m in self._machines])
