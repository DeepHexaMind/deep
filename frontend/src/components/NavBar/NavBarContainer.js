/*
 ** Author: Santosh Kumar Dash
 ** Author URL: http://santoshdash.epizy.com/
 ** Github URL: https://github.com/quintuslabs/fashion-cube
 */

import { connect } from "react-redux";
import NavBar from "./NavBar";

const mapStoreToProps = state => ({
  departments: [],
  cart: state.cart ? state.cart.cart : {}
});

const mapDispatchToProps = dispatch => ({
  getDepartments: () => {},
  getCartByUserId: () => {}
});

export default connect(mapStoreToProps, mapDispatchToProps)(NavBar);
