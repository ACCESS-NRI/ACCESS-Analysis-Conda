#include <mpi.h>
#include <netcdf.h>
#include <netcdf_par.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(call) do { int status = (call); if (status != NC_NOERR) { \
    fprintf(stderr, "%s: %s\n", #call, nc_strerror(status)); \
    MPI_Abort(MPI_COMM_WORLD, status); } } while (0)

int main(int argc, char **argv) {
    int rank, size, file, dim, var;
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    if (argc != 2 || size != 2) MPI_Abort(MPI_COMM_WORLD, 1);
    CHECK(nc_create_par(argv[1], NC_NETCDF4 | NC_CLOBBER,
                        MPI_COMM_WORLD, MPI_INFO_NULL, &file));
    CHECK(nc_def_dim(file, "rank", size, &dim));
    CHECK(nc_def_var(file, "rank", NC_INT, 1, &dim, &var));
    CHECK(nc_enddef(file));
    CHECK(nc_var_par_access(file, var, NC_COLLECTIVE));
    size_t start[] = {(size_t)rank}, count[] = {1};
    CHECK(nc_put_vara_int(file, var, start, count, &rank));
    CHECK(nc_close(file));
    MPI_Barrier(MPI_COMM_WORLD);
    if (rank == 0) {
        int values[2];
        CHECK(nc_open(argv[1], NC_NOWRITE, &file));
        CHECK(nc_inq_varid(file, "rank", &var));
        CHECK(nc_get_var_int(file, var, values));
        CHECK(nc_close(file));
        if (values[0] != 0 || values[1] != 1) MPI_Abort(MPI_COMM_WORLD, 2);
        char version[MPI_MAX_LIBRARY_VERSION_STRING];
        int version_length;
        MPI_Get_library_version(version, &version_length);
        printf("MPI library: %.*s\nNative parallel NetCDF: passed\n", version_length, version);
    }
    MPI_Finalize();
    return 0;
}
