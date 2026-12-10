# Reproducible Vivado project skeleton for XC7Z020-1CLG484C.
# Run with: vivado -mode batch -source scripts/vivado_zc702.tcl
set project_name netgpu_zc702
set project_dir [file normalize "./vivado/$project_name"]
create_project $project_name $project_dir -part xc7z020clg484-1
set_property board_part xilinx.com:zc702:part0:1.2 [current_project]
add_files [glob -nocomplain [file normalize "rtl/fpga/*.sv"]]
set_property top tinygpu_axi4lite [current_fileset]
update_compile_order -fileset sources_1
set_property target_language Verilog [current_project]
create_clock -name clk -period 10.000 [get_ports clk]
set_false_path -from [get_ports reset] -to [all_registers]
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property STATUS [get_runs synth_1]] ne "synth_design Complete!"} { error "synthesis failed" }
report_utilization -file $project_dir/netgpu_utilization.rpt
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
report_timing_summary -file $project_dir/netgpu_timing_summary.rpt
if {[get_property STATUS [get_runs impl_1]] eq "write_bitstream Complete!"} {
  file copy -force [get_property BITSTREAM.FILE [get_runs impl_1]] $project_dir/netgpu.bit
}
