module {
  func.func @vector_add(%ram: memref<256xi8>, %tid: i8) {
    %b = arith.constant 16 : i8
    %c = arith.constant 32 : i8
    %bi = arith.addi %tid, %b : i8
    %ci = arith.addi %tid, %c : i8
    %x = arith.index_castui %tid : i8 to index
    %y = arith.index_castui %bi : i8 to index
    %z = arith.index_castui %ci : i8 to index
    %a0 = memref.load %ram[%x] : memref<256xi8>
    %b0 = memref.load %ram[%y] : memref<256xi8>
    %sum = arith.addi %a0, %b0 : i8
    memref.store %sum, %ram[%z] : memref<256xi8>
    func.return
  }
}
