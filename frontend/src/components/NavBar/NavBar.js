/*
 ** Author: Santosh Kumar Dash
 ** Author URL: http://santoshdash.epizy.com/
 ** Github URL: https://github.com/quintuslabs/fashion-cube
 */

import React, { Component } from "react";
import { Link } from "react-router-dom";
import HomeCartView from "../HomeCartView";
import MobileMenu from "../MobileMenu";
import device, { size } from "../../modules/mediaQuery";
import MediaQuery from "react-responsive";

class NavBar extends Component {
  constructor(props) {
    super(props);
    this.state = {
      modalShow: false,
      activeclass: false,
    };
  }

  componentDidMount() {
    if (Object.keys(this.props.cart).length < 1) {
      this.props.getCartByUserId();
    }
    // Clean up any stuck modal backdrop on mount
    document.body.classList.remove('modal-open')
    document.body.style.paddingRight = ''
    const backdrop = document.querySelector('.modal-backdrop')
    if (backdrop) backdrop.parentNode.removeChild(backdrop)
  }

  showHideModal = () => {
    const next = !this.state.modalShow
    this.setState({ modalShow: next })
    if (!next) {
      // Clean up stuck Bootstrap modal backdrop
      document.body.classList.remove('modal-open')
      document.body.style.paddingRight = ''
      const backdrop = document.querySelector('.modal-backdrop')
      if (backdrop) backdrop.parentNode.removeChild(backdrop)
    }
  };

  handleMenuClicked = () => {
    this.setState({ activeclass: !this.state.activeclass });
  };
  render() {
    const { departments, cart } = this.props;

    return (
      <div className="main_nav_container">
        <div className="container">
          <div className="row">
            <div className="col-lg-12 text-right">
              <div className="logo_container">
                <Link to="/overfitted" style={{ display: 'inline-flex', alignItems: 'center', gap: '10px' }}>
                  <img
                    src={require('../../assets/images/logo.jpg')}
                    alt="Overfitted"
                    style={{ width: '40px', height: '40px', objectFit: 'contain', borderRadius: '8px' }}
                  />
                  Over<span>fitted</span>
                </Link>
              </div>
              <nav className="navbar">
                <ul className="navbar_menu">
                  <li>
                    <Link to="/home">accueil</Link>
                  </li>
                  <li className="mega-drop-down">
                    <a href="#">
                      boutique <i className="fa fa-angle-down"></i>
                    </a>

                    <div className="mega-menu">
                      <div className="mega-menu-wrap">
                        {departments &&
                          departments.map((item, index) => {
                            return (
                              <div className="mega-menu-content" key={index}>
                                <h5>{item.departmentName}</h5>
                                <ul className="stander">
                                  {item.categories.split(",").map((i, idx) => {
                                    return (
                                      <li key={idx}>
                                        <a
                                          href={`/overfitted/shops/${item.departmentName}/${i}`}
                                        >
                                          {i}
                                        </a>
                                      </li>
                                    );
                                  })}
                                </ul>
                              </div>
                            );
                          })}
                      </div>
                    </div>
                  </li>

                  <li>
                    <Link to="/overfitted/morphologie">morphologie</Link>
                  </li>
                  <li>
                    <Link to="/overfitted/tenues">tenues</Link>
                  </li>
                  <li>
                    <a href="contact.html">contact</a>
                  </li>

                </ul>
                <ul className="navbar_user">
                  <li>
                    <a href="#">
                      <i className="fa fa-search" aria-hidden="true"></i>
                    </a>
                  </li>
                  <li>
                    <a href="#">
                      <i className="fa fa-user" aria-hidden="true"></i>
                    </a>
                  </li>
                  <li className="checkout">
                    <a href="#" onClick={() => this.showHideModal()}>
                      <i className="fas fa-shopping-bag"></i>
                      {cart.totalQty !== undefined && (
                        <span id="checkout_items" className="checkout_items">
                          {cart.totalQty}
                        </span>
                      )}
                    </a>
                  </li>
                </ul>
                <div
                  className="hamburger_container"
                  onClick={() => this.handleMenuClicked()}
                >
                  <i className="fa fa-bars" aria-hidden="true"></i>
                </div>
              </nav>
            </div>
          </div>
        </div>
        <MediaQuery query={device.max.tabletL}>
          <MobileMenu
            activeClass={this.state.activeclass}
            onClose={() => this.handleMenuClicked()}
          />
        </MediaQuery>
        {this.state.modalShow ? (
          <HomeCartView
            cart={cart}
            show={this.state.modalShow}
            onHide={() => this.showHideModal()}
          />
        ) : null}
      </div>
    );
  }
}

export default NavBar;
