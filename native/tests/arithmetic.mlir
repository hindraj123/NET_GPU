module {
  func.func @arithmetic(%ram: memref<256xi8>, %id: i8) {
    %base = arith.constant -8 : i8
    %three = arith.constant 3 : i8
    %sum = arith.addi %id, %base : i8
    %product = arith.muli %sum, %three : i8
    %diff = arith.subi %product, %id : i8
    %q = arith.divui %diff, %three : i8
    %addr = arith.index_castui %id : i8 to index
    memref.store %q, %ram[%addr] : memref<256xi8>
    func.return
  }
}
