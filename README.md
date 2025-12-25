# Multithreading & Linux Kernel Module (Lab 3)

An implementation of synchronization mechanisms, multithreaded programming, and Linux Kernel Modules (LKM) for the Operating Systems course. This project explores low-level locking, parallel computing with Pthreads, and kernel-user space communication via the Proc file system.

## Features

This project is divided into three main sections:

### 1. Synchronization (Spinlock)
* **Pthread Spinlock**: Protects critical sections using standard POSIX spinlocks (`pthread_spin_lock`).
* **Custom Spinlock**: Implements a spinlock from scratch using inline assembly and the atomic `xchg` instruction to prevent race conditions.
    * Ensures thread safety when multiple threads increment a shared variable concurrently.

### 2. Multithreading (Matrix Multiplication)
* **Single-threaded**: Performs matrix multiplication using a single thread.
* **Multi-threaded**: Optimizes matrix multiplication by splitting the workload across two threads using the `pthread` library.
    * Demonstrates performance improvements and parallel execution.

### 3. Linux Kernel Module (LKM)
* **Proc File System**: Creates a custom `/proc` entry (`/proc/Mythread_info`) to interact with the kernel.
* **Kernel-User Communication**:
    * **Read Operation**: Retrieves process information (PID, TID, Priority, State) from the kernel and displays it in user space.
    * **Write Operation**: Sends strings from user space to the kernel, demonstrating `copy_from_user` and `copy_to_user` functions.
* **Kernel Logging**: Utilizes `dmesg` to log kernel activities.

---

## Project Structure

```text
.
├── 1/                          # Assignment 1: Locks
│   ├── 1_1/                    # Pthread Spinlock
│   └── 1_2/                    # Custom Assembly Spinlock
├── 2/                          # Assignment 2: Matrix Multiplication
│   ├── 2_1.c                   # Single-thread implementation
│   └── 2_2.c                   # Multi-thread implementation
└── 3/                          # Assignment 3: Kernel Module
    ├── 3_1/                    # Proc file Read operation
    └── 3_2/                    # Proc file Read & Write operation
        ├── My_Kernel.c         # Kernel Module Source
        └── 3_2.c               # User Space Tester
```
## Compilation & Usage
### Prerequisites
* GCC Compiler
* Make tool
* Linux Headers (for Kernel Module compilation)
* Install: sudo apt install linux-headers-$(uname -r)

### 1. Locks & Multithreading
Navigate to the respective directory and use make:

```Bash
cd 1/1_1
make
# Output: Success (a=20000)
```
### 2. Kernel Module 
To compile and insert the kernel module:
```Bash
cd 3/3_2
# 1. Compile the module (ensure correct GCC version if needed)
make all CC=gcc-12

# 2. Load the module into the kernel
make load

# 3. Run the user-space test program
make Prog_1thread
```
Clean up: Always remember to remove the module after testing:
```Bash
make unload
make clean
```
## Testing Examples
### Spinlock Validation
```Plaintext
hw@u22:~/os/LAB3/1/1_2$ make
Success
```
### Kernel Module Output
Accessing /proc/Mythread_info to retrieve current process metadata:
```Plaintext
Thread 1 says hello!
PID: 6128, TID: 6129, time: 9160
```
Note: This project requires root privileges (sudo) for inserting/removing kernel modules.